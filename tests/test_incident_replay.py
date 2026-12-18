from collections import Counter
from dataclasses import replace

from incident_replay import (
    Match,
    StageCandidate,
    TelemetryMatch,
    evaluate,
    load_degraded_events,
    load_events,
    load_tickets,
    select_hybrid_match,
    telemetry_matches,
    tfidf_matches,
)


def test_replay_contains_interleaved_labeled_outages_with_identical_complaints():
    tickets = load_tickets()

    assert len({ticket.ticket_id for ticket in tickets}) == len(tickets)
    assert Counter(ticket.outage_id for ticket in tickets) == {
        "issuer_callback": 12,
        "merchant_settlement": 12,
    }
    assert tickets[0].outage_id != tickets[1].outage_id
    assert tickets[0].text == tickets[1].text


def test_tfidf_decisions_do_not_depend_on_future_tickets():
    tickets = load_tickets()
    initial_matches = tfidf_matches(tickets[:8])

    assert tfidf_matches(tickets)[:8] == initial_matches
    assert initial_matches[0].matched_ticket_id is None
    assert initial_matches[1].matched_ticket_id == tickets[0].ticket_id


def test_pairwise_scores_include_indirect_merges_and_missed_pairs():
    tickets = load_tickets()[:4]
    first, second, third, fourth = tickets
    result = evaluate(
        tickets,
        [
            Match(None, 0.0),
            Match(first.ticket_id, 1.0),
            Match(second.ticket_id, 0.8),
            Match(None, 0.2),
        ],
    )

    assert result["clusters"] == 2
    assert result["correct_pairs"] == 1
    assert result["false_merge_pairs"] == 2
    assert result["missed_same_outage_pairs"] == 1
    assert result["pairwise_precision"] == 1 / 3
    assert result["pairwise_recall"] == 1 / 2
    assert [link["ticket_id"] for link in result["cross_outage_links"]] == [
        second.ticket_id,
        third.ticket_id,
    ]
    assert result["decisions"][-1]["cluster_id"] == fourth.ticket_id


def test_payment_events_separate_the_outages_without_text_or_labels():
    tickets = load_tickets()
    events = load_events()
    matches = telemetry_matches(tickets, events)

    assert matches[0].failed_stage == "issuer_approval"
    assert matches[1].failed_stage == "merchant_settlement"
    assert matches[0].matched_ticket_id is None
    assert matches[1].matched_ticket_id is None
    assert len({ticket.transaction_id for ticket in tickets}) == len(tickets)
    assert all(
        event.transaction_id == ticket.transaction_id and event.observed_at <= ticket.reported_at
        for ticket, match in zip(tickets, matches, strict=True)
        for event in match.observed_events
    )
    blind_tickets = [replace(ticket, outage_id="", text="") for ticket in tickets]
    assert telemetry_matches(blind_tickets, events) == matches

    result = evaluate(tickets, matches)
    assert result["clusters"] == 2
    assert result["correct_pairs"] == 132
    assert result["false_merge_pairs"] == 0
    assert result["missed_same_outage_pairs"] == 0


def test_future_timeout_and_another_transactions_events_cannot_explain_a_ticket():
    first, second = load_tickets()[:2]
    events = load_events()
    future_events = [
        replace(event, observed_at="2026-11-18T09:11:00Z")
        if event.transaction_id == first.transaction_id and event.status == "timed_out"
        else event
        for event in events
    ]
    # Make an unrelated merchant failure visible before the issuer ticket arrives.
    foreign_events = [
        replace(event, observed_at="2026-11-18T09:00:13Z")
        for event in events
        if event.transaction_id == second.transaction_id and event.status == "timed_out"
    ]

    match, = telemetry_matches([first], future_events + foreign_events)

    assert match.failed_stage is None
    assert match.matched_ticket_id is None
    assert [event.status for event in match.observed_events] == ["pending"]


def test_settlement_timeout_requires_an_observed_issuer_approval():
    merchant_ticket = load_tickets()[1]
    events = [
        event for event in load_events()
        if event.transaction_id != merchant_ticket.transaction_id
        or event.stage != "issuer_approval"
    ]

    match, = telemetry_matches([merchant_ticket], events)

    assert match.failed_stage is None
    assert match.matched_ticket_id is None
    assert [event.status for event in match.observed_events] == ["timed_out"]


def test_degraded_events_preserve_occurrence_time_and_remove_dropped_events():
    original = load_events()
    degraded, disruptions = load_degraded_events(original)
    by_id = {event.event_id: event for event in degraded}

    assert len(original) == 67
    assert len(degraded) == 61
    assert Counter(row["action"] for row in disruptions) == {"drop": 6, "delay": 5}
    assert "EV-010" not in by_id
    assert by_id["EV-013"].occurred_at == "2026-11-18T09:02:03Z"
    assert by_id["EV-013"].observed_at == "2026-11-18T09:02:38Z"


def test_delayed_timeout_cannot_replace_a_newer_settlement_already_observed():
    ticket = load_tickets()[11]
    degraded, _ = load_degraded_events(load_events())
    later_ticket = replace(ticket, ticket_id="followup", reported_at="2026-11-18T09:06:00Z")

    at_arrival, at_followup = telemetry_matches([ticket, later_ticket], degraded)

    assert at_arrival.failed_stage is None
    assert [event.event_id for event in at_arrival.observed_events] == ["EV-033", "EV-035"]
    assert at_followup.failed_stage is None
    assert [event.event_id for event in at_followup.observed_events] == ["EV-033", "EV-039"]


def test_hybrid_abstains_when_two_failure_stages_have_near_identical_scores():
    observation = TelemetryMatch(None, None, None, ())
    candidates = [
        StageCandidate("R01", "issuer_approval", 1.0),
        StageCandidate("R03", "issuer_approval", 1.0),
        StageCandidate("R02", "merchant_settlement", 1.0),
    ]

    match = select_hybrid_match(observation, candidates)

    assert match.matched_ticket_id is None
    assert match.reason == "ambiguous_stage"
    assert match.candidates == (candidates[0], candidates[2])


def test_partial_issuer_approval_excludes_issuer_failure_candidates():
    tickets = load_tickets()
    degraded, _ = load_degraded_events(load_events())
    observation = telemetry_matches(tickets[:4], degraded)[-1]
    candidates = [
        StageCandidate("R01", "issuer_approval", 0.99),
        StageCandidate("R02", "merchant_settlement", 0.80),
    ]

    match = select_hybrid_match(observation, candidates)

    assert observation.failed_stage is None
    assert match.matched_ticket_id == "R02"
    assert match.reason == "faiss_fallback"
    assert match.candidates == (candidates[1],)
