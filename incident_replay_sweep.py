"""Measure replay stability across seeded payment-event delivery disruptions."""

import argparse
import json
from collections.abc import Sequence
from itertools import product
from pathlib import Path
from random import Random
from statistics import mean, stdev

from incident_replay import (
    HYBRID_MIN_SIMILARITY,
    HYBRID_STAGE_MARGIN,
    TFIDF_THRESHOLD,
    Match,
    PaymentEvent,
    ReplayTicket,
    delay_event,
    evaluate,
    hybrid_matches,
    load_events,
    load_tickets,
    prepare_faiss,
    telemetry_matches,
    tfidf_matches,
)


DEFAULT_RATES = (0.0, 0.10, 0.25, 0.40)
DELAY_SECONDS = (35, 85)
METRICS = ("pairwise_precision", "pairwise_recall", "false_merge_pairs")


def sample_delivery(
    events: list[PaymentEvent], seed: int, drop_rate: float, delay_rate: float
) -> tuple[list[PaymentEvent], list[dict]]:
    """Use the seed's same event rankings and delay durations at every rate."""
    ordered = sorted(events, key=lambda event: event.event_id)
    rng = Random(seed)
    drop_order = rng.sample(ordered, len(ordered))
    delay_order = rng.sample(ordered, len(ordered))
    delays = {event.event_id: rng.randint(*DELAY_SECONDS) for event in ordered}
    drop_count = round(len(ordered) * drop_rate)
    dropped = {event.event_id for event in drop_order[:drop_count]}
    survivors = [event.event_id for event in delay_order if event.event_id not in dropped]
    delayed = set(survivors[:round(len(survivors) * delay_rate)])

    delivered = []
    disruptions = []
    for event in ordered:
        event_id = event.event_id
        if event_id in dropped:
            disruptions.append({"event_id": event_id, "action": "drop", "delay_seconds": None})
        elif event_id in delayed:
            seconds = delays[event_id]
            delivered.append(delay_event(event, seconds))
            disruptions.append({"event_id": event_id, "action": "delay", "delay_seconds": seconds})
        else:
            delivered.append(event)
    return sorted(delivered, key=lambda event: (event.observed_at, event.event_id)), disruptions


def score(tickets: list[ReplayTicket], matches: Sequence[Match]) -> dict:
    result = evaluate(tickets, matches)
    return {metric: result[metric] for metric in (*METRICS, "correct_pairs")}


def summarize(trials: Sequence[dict]) -> dict:
    summaries = {}
    for name in trials[0]["matchers"]:
        scores = [trial["matchers"][name] for trial in trials]
        metrics = {}
        for metric in METRICS:
            values = [result[metric] for result in scores]
            metrics[metric] = {
                "mean": mean(values),
                "sample_sd": stdev(values) if len(values) > 1 else 0.0,
                "min": min(values),
                "max": max(values),
            }
        summaries[name] = {
            **metrics,
            "runs_with_false_merges": sum(result["false_merge_pairs"] > 0 for result in scores),
            "runs_without_predicted_pairs": sum(
                result["false_merge_pairs"] + result["correct_pairs"] == 0 for result in scores
            ),
        }
    return {"run_count": len(trials), "matchers": summaries}


def run_sweep(
    tickets: list[ReplayTicket],
    events: list[PaymentEvent],
    seeds: Sequence[int],
    drop_rates: Sequence[float],
    delay_rates: Sequence[float],
) -> dict:
    faiss, vectors = prepare_faiss(tickets)
    text_scores = {"FAISS": score(tickets, faiss), "TF-IDF": score(tickets, tfidf_matches(tickets))}
    cells = []
    degraded_trials = []
    for drop_rate, delay_rate in product(drop_rates, delay_rates):
        trials = []
        for seed in seeds:
            delivered, disruptions = sample_delivery(events, seed, drop_rate, delay_rate)
            telemetry = telemetry_matches(tickets, delivered)
            hybrid = hybrid_matches(tickets, telemetry, vectors)
            trials.append({
                "seed": seed,
                "dropped_count": len(events) - len(delivered),
                "delayed_count": sum(edit["action"] == "delay" for edit in disruptions),
                "telemetry_confirmed_tickets": sum(match.failed_stage is not None for match in telemetry),
                "hybrid_fallback_links": sum(match.reason == "faiss_fallback" for match in hybrid),
                "disruptions": disruptions,
                "matchers": {
                    **text_scores,
                    "Telemetry": score(tickets, telemetry),
                    "Hybrid": score(tickets, hybrid),
                },
            })
        cells.append({
            "drop_rate": drop_rate,
            "delay_rate": delay_rate,
            "summary": summarize(trials),
            "trials": trials,
        })
        if drop_rate or delay_rate:
            degraded_trials.extend(trials)
    return {
        "ticket_count": len(tickets),
        "original_event_count": len(events),
        "seeds": list(seeds),
        "drop_rates": list(drop_rates),
        "delay_rates_of_surviving_events": list(delay_rates),
        "delay_seconds_inclusive": list(DELAY_SECONDS),
        "tfidf_threshold": TFIDF_THRESHOLD,
        "hybrid_min_similarity": HYBRID_MIN_SIMILARITY,
        "hybrid_stage_margin": HYBRID_STAGE_MARGIN,
        "degraded_summary": summarize(degraded_trials) if degraded_trials else None,
        "rate_cells": cells,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=30, help="Number of consecutive seeds from zero.")
    parser.add_argument("--drop-rates", type=float, nargs="+", default=DEFAULT_RATES)
    parser.add_argument("--delay-rates", type=float, nargs="+", default=DEFAULT_RATES)
    parser.add_argument("--output", type=Path, help="Write per-rate summaries and per-seed trials as JSON.")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    for name, rates in (("--drop-rates", args.drop_rates), ("--delay-rates", args.delay_rates)):
        if len(set(rates)) != len(rates) or not all(0 <= rate <= 1 for rate in rates):
            parser.error(f"{name} must contain unique fractions from 0 to 1")

    report = run_sweep(load_tickets(), load_events(), range(args.seeds), args.drop_rates, args.delay_rates)
    cells = report["rate_cells"]
    print(f"{len(cells)} rate settings x {args.seeds} seeds = {len(cells) * args.seeds} replay trials.")
    summary = report["degraded_summary"] or cells[0]["summary"]
    scope = "degraded" if report["degraded_summary"] else "complete"
    print(f"Mean +/- sample SD across {summary['run_count']} {scope} trials")
    print(f"{'Matcher':<10} {'Precision':>18} {'Recall':>18} {'False pairs':>16} {'Runs with false merges':>23}")
    for name, scores in summary["matchers"].items():
        precision, recall, false_pairs = (scores[metric] for metric in METRICS)
        print(
            f"{name:<10} {precision['mean']:>7.1%} +/- {precision['sample_sd']:>5.1%} "
            f"{recall['mean']:>7.1%} +/- {recall['sample_sd']:>5.1%} "
            f"{false_pairs['mean']:>6.1f} +/- {false_pairs['sample_sd']:>4.1f} "
            f"{scores['runs_with_false_merges']:>14}/{summary['run_count']}"
        )

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Detailed report saved to {args.output}")


if __name__ == "__main__":
    main()
