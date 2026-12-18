"""Replay labeled complaints and compare online duplicate matching policies."""

import argparse
import csv
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numpy import ndarray


FIXTURE_PATH = Path(__file__).resolve().parent / "data" / "incident_replay.csv"
EVENTS_PATH = FIXTURE_PATH.with_name("incident_replay_events.csv")
DISRUPTIONS_PATH = FIXTURE_PATH.with_name("incident_replay_event_disruptions.csv")
TFIDF_THRESHOLD = 0.42
HYBRID_MIN_SIMILARITY = 0.65
HYBRID_STAGE_MARGIN = 0.05


@dataclass(frozen=True)
class ReplayTicket:
    ticket_id: str
    transaction_id: str
    reported_at: str
    outage_id: str
    workflow_category: str
    text: str


@dataclass(frozen=True)
class Match:
    matched_ticket_id: str | None
    similarity: float | None


@dataclass(frozen=True)
class PaymentEvent:
    event_id: str
    transaction_id: str
    observed_at: str
    stage: str
    status: str
    occurred_at: str


@dataclass(frozen=True)
class TelemetryMatch(Match):
    failed_stage: str | None
    observed_events: tuple[PaymentEvent, ...]


@dataclass(frozen=True)
class StageCandidate:
    ticket_id: str
    stage: str
    similarity: float


@dataclass(frozen=True)
class HybridMatch(TelemetryMatch):
    reason: str
    candidates: tuple[StageCandidate, ...] = ()


def load_tickets() -> list[ReplayTicket]:
    with FIXTURE_PATH.open(encoding="utf-8", newline="") as source:
        tickets = [ReplayTicket(**row) for row in csv.DictReader(source)]
    return sorted(tickets, key=lambda ticket: (ticket.reported_at, ticket.ticket_id))


def load_events() -> list[PaymentEvent]:
    with EVENTS_PATH.open(encoding="utf-8", newline="") as source:
        return [PaymentEvent(**row, occurred_at=row["observed_at"]) for row in csv.DictReader(source)]


def delay_event(event: PaymentEvent, seconds: int) -> PaymentEvent:
    if seconds <= 0:
        raise ValueError(f"Delay for {event.event_id} must be positive")
    observed = datetime.fromisoformat(event.observed_at.replace("Z", "+00:00"))
    delayed = observed + timedelta(seconds=seconds)
    return replace(event, observed_at=delayed.isoformat().replace("+00:00", "Z"))


def load_degraded_events(events: list[PaymentEvent]) -> tuple[list[PaymentEvent], list[dict]]:
    events_by_id = {event.event_id: event for event in events}
    disruptions = []
    with DISRUPTIONS_PATH.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            event_id = row["event_id"]
            event = events_by_id[event_id]
            if row["action"] == "drop":
                del events_by_id[event_id]
                disruptions.append({**row, "delay_seconds": None})
            elif row["action"] == "delay":
                delay = int(row["delay_seconds"])
                events_by_id[event_id] = delay_event(event, delay)
                disruptions.append({**row, "delay_seconds": delay})
            else:
                raise ValueError(f"Unknown event disruption: {row['action']}")
    delivered = sorted(events_by_id.values(), key=lambda event: (event.observed_at, event.event_id))
    return delivered, disruptions


def select_hybrid_match(
    observation: TelemetryMatch, ranked_candidates: Sequence[StageCandidate]
) -> HybridMatch:
    if observation.failed_stage is not None:
        return HybridMatch(
            observation.matched_ticket_id, None, observation.failed_stage,
            observation.observed_events, "telemetry",
        )

    states = {event.stage: event.status for event in observation.observed_events}
    approval = states.get("issuer_approval")
    settlement = states.get("merchant_settlement")
    if settlement == "settled" or (approval == "timed_out" and settlement is not None):
        return HybridMatch(None, None, None, observation.observed_events, "settled_or_conflicting")

    reached_settlement = approval == "approved" or settlement is not None
    candidates_by_stage: dict[str, StageCandidate] = {}
    for candidate in ranked_candidates:
        if reached_settlement and candidate.stage != "merchant_settlement":
            continue
        candidates_by_stage.setdefault(candidate.stage, candidate)

    candidates = tuple(candidates_by_stage.values())
    if not candidates:
        return HybridMatch(None, None, None, observation.observed_events, "no_eligible_anchor")

    best = candidates[0]
    matched_id = None
    if best.similarity < HYBRID_MIN_SIMILARITY:
        reason = "below_similarity_cutoff"
    elif len(candidates) > 1 and best.similarity - candidates[1].similarity < HYBRID_STAGE_MARGIN:
        reason = "ambiguous_stage"
    else:
        reason = "faiss_fallback"
        matched_id = best.ticket_id
    return HybridMatch(matched_id, best.similarity, None, observation.observed_events, reason, candidates)


def prepare_faiss(tickets: list[ReplayTicket]) -> tuple[list[Match], list["ndarray"]]:
    """Run the fixed text baseline and retain its embeddings for hybrid replays."""
    from src.embedding_engine import DeduplicationEngine

    with TemporaryDirectory(prefix="clarityai-replay-") as directory:
        engine = DeduplicationEngine(state_dir=directory)
        matches = []
        vectors = []
        for ticket in tickets:
            result = engine.check_duplicate(
                ticket.ticket_id, ticket.text, category=ticket.workflow_category
            )
            matches.append(Match(result["matched_ticket_id"], result["similarity_score"]))
            vectors.append(engine.embed(ticket.text))
    return matches, vectors


def hybrid_matches(
    tickets: list[ReplayTicket],
    observations: Sequence[TelemetryMatch],
    vectors: Sequence["ndarray"],
) -> list[HybridMatch]:
    import faiss

    if not tickets:
        return []

    anchor_index = faiss.IndexFlatIP(vectors[0].shape[1])
    anchors: list[tuple[str, str]] = []
    matches = []
    for ticket, observation, vector in zip(tickets, observations, vectors, strict=True):
        candidates = []
        if observation.failed_stage is not None:
            anchor_index.add(vector)
            anchors.append((ticket.ticket_id, observation.failed_stage))
        elif anchors:
            scores, neighbors = anchor_index.search(vector, k=len(anchors))
            candidates = [
                StageCandidate(*anchors[index], float(score))
                for index, score in zip(neighbors[0], scores[0], strict=True)
            ]
        matches.append(select_hybrid_match(observation, candidates))
    return matches


def faiss_and_hybrid_matches(
    tickets: list[ReplayTicket], observations: Sequence[TelemetryMatch]
) -> tuple[list[Match], list[HybridMatch]]:
    matches, vectors = prepare_faiss(tickets)
    return matches, hybrid_matches(tickets, observations, vectors)


def tfidf_matches(tickets: list[ReplayTicket]) -> list[Match]:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    matches = []
    observed_texts = []
    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    for ticket in tickets:
        observed_texts.append(ticket.text)
        if len(observed_texts) == 1:
            matches.append(Match(None, 0.0))
            continue

        # Refit on the observed prefix through the current query.
        vectors = vectorizer.fit_transform(observed_texts)
        scores = cosine_similarity(vectors[-1], vectors[:-1])[0]
        best_index = int(scores.argmax())
        similarity = float(scores[best_index])
        matched_id = tickets[best_index].ticket_id if similarity >= TFIDF_THRESHOLD else None
        matches.append(Match(matched_id, similarity))
    return matches


def identify_failed_stage(states: dict[str, PaymentEvent]) -> str | None:
    approval = states.get("issuer_approval")
    settlement = states.get("merchant_settlement")
    if approval is None:
        return None
    if approval.status == "timed_out" and settlement is None:
        return approval.stage
    if approval.status == "approved" and settlement and settlement.status == "timed_out":
        return settlement.stage
    return None


def telemetry_matches(
    tickets: list[ReplayTicket], events: list[PaymentEvent]
) -> list[TelemetryMatch]:
    """Link tickets by failure stage using events observed by each arrival."""
    event_stream = iter(sorted(events, key=lambda event: (event.observed_at, event.event_id)))
    next_event = next(event_stream, None)
    states_by_transaction: dict[str, dict[str, PaymentEvent]] = {}
    first_ticket_by_stage: dict[str, str] = {}
    matches = []
    for ticket in tickets:
        while next_event is not None and next_event.observed_at <= ticket.reported_at:
            transaction_states = states_by_transaction.setdefault(next_event.transaction_id, {})
            previous = transaction_states.get(next_event.stage)
            if previous is None or (next_event.occurred_at, next_event.event_id) > (
                previous.occurred_at, previous.event_id
            ):
                transaction_states[next_event.stage] = next_event
            next_event = next(event_stream, None)

        states = states_by_transaction.get(ticket.transaction_id, {})
        stage = identify_failed_stage(states)
        matched_id = None
        if stage is not None:
            matched_id = first_ticket_by_stage.get(stage)
            first_ticket_by_stage.setdefault(stage, ticket.ticket_id)
        matches.append(TelemetryMatch(matched_id, None, stage, tuple(states.values())))
    return matches


def evaluate(tickets: list[ReplayTicket], matches: Sequence[Match]) -> dict:
    """Score final clusters and record direct links between different outages."""
    labels = {ticket.ticket_id: ticket.outage_id for ticket in tickets}
    assignments = {}
    decisions = []
    cross_outage_links = []
    for ticket, match in zip(tickets, matches, strict=True):
        matched_id = match.matched_ticket_id
        cluster_id = assignments[matched_id] if matched_id is not None else ticket.ticket_id
        assignments[ticket.ticket_id] = cluster_id
        decision = {"ticket_id": ticket.ticket_id, "cluster_id": cluster_id, **asdict(match)}
        decisions.append(decision)
        if matched_id is not None and labels[matched_id] != ticket.outage_id:
            cross_outage_links.append(decision)

    true_positives = 0
    false_merges = 0
    missed_pairs = 0
    for first, second in combinations(tickets, 2):
        same_outage = first.outage_id == second.outage_id
        same_cluster = assignments[first.ticket_id] == assignments[second.ticket_id]
        if same_outage and same_cluster:
            true_positives += 1
        elif same_cluster:
            false_merges += 1
        elif same_outage:
            missed_pairs += 1

    predicted_pairs = true_positives + false_merges
    expected_pairs = true_positives + missed_pairs
    precision = true_positives / predicted_pairs if predicted_pairs else 0.0
    recall = true_positives / expected_pairs if expected_pairs else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "clusters": len(set(assignments.values())),
        "pairwise_precision": precision,
        "pairwise_recall": recall,
        "pairwise_f1": f1,
        "correct_pairs": true_positives,
        "false_merge_pairs": false_merges,
        "missed_same_outage_pairs": missed_pairs,
        "cross_outage_links": cross_outage_links,
        "decisions": decisions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write scores and per-ticket decisions as JSON.")
    parser.add_argument(
        "--scenario", choices=("degraded", "complete"), default="degraded",
        help="Replay missing and delayed events (default) or the complete event stream.",
    )
    args = parser.parse_args()

    tickets = load_tickets()
    events = load_events()
    disruptions = []
    if args.scenario == "degraded":
        events, disruptions = load_degraded_events(events)
    payment_matches = telemetry_matches(tickets, events)
    faiss, hybrid = faiss_and_hybrid_matches(tickets, payment_matches)
    results = {
        "FAISS": evaluate(tickets, faiss),
        "TF-IDF": evaluate(tickets, tfidf_matches(tickets)),
        "Telemetry": evaluate(tickets, payment_matches),
        "Hybrid": evaluate(tickets, hybrid),
    }
    outage_count = len({ticket.outage_id for ticket in tickets})
    print(f"Payment outage replay ({args.scenario}; {len(tickets)} tickets, {outage_count} labeled outages)")
    print(f"{'Matcher':<10} {'Clusters':>8} {'Precision':>10} {'Recall':>8} {'F1':>8} "
          f"{'False pairs':>12} {'Missed pairs':>13} {'Cross-links':>12}")
    for name, result in results.items():
        print(
            f"{name:<10} {result['clusters']:>8} {result['pairwise_precision']:>10.1%} "
            f"{result['pairwise_recall']:>8.1%} {result['pairwise_f1']:>8.1%} "
            f"{result['false_merge_pairs']:>12} {result['missed_same_outage_pairs']:>13} "
            f"{len(result['cross_outage_links']):>12}"
        )

    supported_tickets = sum(match.failed_stage is not None for match in payment_matches)
    print(f"Payment events identified a failed stage for {supported_tickets}/{len(tickets)} tickets.")
    fallback_links = sum(match.reason == "faiss_fallback" for match in hybrid)
    abstained = len(tickets) - supported_tickets - fallback_links
    print(f"Hybrid added {fallback_links} FAISS links and abstained on {abstained} tickets.")
    labels = {ticket.ticket_id: ticket.outage_id for ticket in tickets}
    for name, result in results.items():
        for link in result["cross_outage_links"][:3]:
            current = link["ticket_id"]
            previous = link["matched_ticket_id"]
            evidence = (
                f"similarity {link['similarity']:.3f}"
                if link["similarity"] is not None
                else f"failed stage {link['failed_stage']}"
            )
            print(f"{name} false link: {current} ({labels[current]}) -> "
                  f"{previous} ({labels[previous]}), {evidence}")

    if args.output:
        report = {
            "scenario": args.scenario,
            "tickets": [asdict(ticket) for ticket in tickets],
            "payment_events": [asdict(event) for event in events],
            "event_disruptions": disruptions,
            "tfidf_threshold": TFIDF_THRESHOLD,
            "hybrid_min_similarity": HYBRID_MIN_SIMILARITY,
            "hybrid_stage_margin": HYBRID_STAGE_MARGIN,
            "matchers": results,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Detailed report saved to {args.output}")


if __name__ == "__main__":
    main()
