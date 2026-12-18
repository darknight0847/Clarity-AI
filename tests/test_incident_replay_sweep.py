import pytest

from incident_replay import load_events
from incident_replay_sweep import sample_delivery, summarize


def test_seed_reproduces_the_same_disruptions_independent_of_fixture_order():
    events = load_events()
    delivered, disruptions = sample_delivery(events, seed=7, drop_rate=0.25, delay_rate=0.40)
    repeat = sample_delivery(list(reversed(events)), seed=7, drop_rate=0.25, delay_rate=0.40)
    different = sample_delivery(events, seed=8, drop_rate=0.25, delay_rate=0.40)

    assert (delivered, disruptions) == repeat
    assert disruptions != different[1]
    assert len(delivered) == 50
    assert sum(edit["action"] == "delay" for edit in disruptions) == 20
    assert len({edit["event_id"] for edit in disruptions}) == len(disruptions)
    assert all(event.observed_at >= event.occurred_at for event in delivered)


def test_rate_cells_reuse_the_seeds_event_order_and_delay_durations():
    events = load_events()
    _, light = sample_delivery(events, seed=7, drop_rate=0.10, delay_rate=0.10)
    _, more_missing = sample_delivery(events, seed=7, drop_rate=0.40, delay_rate=0.10)
    _, more_delayed = sample_delivery(events, seed=7, drop_rate=0.10, delay_rate=0.40)

    missing_light = {edit["event_id"] for edit in light if edit["action"] == "drop"}
    missing_heavy = {edit["event_id"] for edit in more_missing if edit["action"] == "drop"}
    delayed_light = {(edit["event_id"], edit["delay_seconds"]) for edit in light if edit["action"] == "delay"}
    delayed_heavy = {(edit["event_id"], edit["delay_seconds"]) for edit in more_delayed if edit["action"] == "delay"}
    assert missing_light < missing_heavy
    assert delayed_light < delayed_heavy
    assert sample_delivery(events, seed=7, drop_rate=0.0, delay_rate=0.0) == (events, [])


def test_summary_counts_false_merge_runs_and_zero_pair_runs_separately():
    result = summarize([
        {"matchers": {"Hybrid": {
            "pairwise_precision": 0.0, "pairwise_recall": 0.0, "correct_pairs": 0, "false_merge_pairs": 0,
        }}},
        {"matchers": {"Hybrid": {
            "pairwise_precision": 0.5, "pairwise_recall": 0.4, "correct_pairs": 4, "false_merge_pairs": 4,
        }}},
    ])

    scores = result["matchers"]["Hybrid"]
    assert result["run_count"] == 2
    assert scores["runs_with_false_merges"] == scores["runs_without_predicted_pairs"] == 1
    assert scores["false_merge_pairs"] == {
        "mean": 2, "sample_sd": pytest.approx(2.828427), "min": 0, "max": 4,
    }
