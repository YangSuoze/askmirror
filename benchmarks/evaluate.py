"""Run from the repo root with python -m benchmarks.evaluate. Synthetic prompts only."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from time import monotonic

from askmirror.classifier import LABELS, Settings, classify


def evaluate(cases, predict):
    results = Counter()
    times = []
    for i, (expected, previous, text) in enumerate(cases, 1):
        start = monotonic()
        actual = predict(text, {"assistant": previous} if previous else None)
        times.append(monotonic() - start)
        results[expected, actual] += 1
        if expected != actual:
            print(f"#{i}: {expected} -> {actual}", flush=True)
    correct = sum(results[label, label] for label in LABELS)
    review = sum(results[label, "review"] for label in LABELS)
    decided = len(cases) - review
    print("expected", *LABELS, "review")
    for label in LABELS:
        print(label, *(results[label, choice] for choice in (*LABELS, "review")))
    print(f"{correct} correct, {decided - correct} wrong, {review} review, {len(cases)} total")
    print(f"Coverage {decided / len(cases):.1%}, accuracy over all {correct / len(cases):.1%}")
    if decided:
        print(f"Accuracy on decisions {correct / decided:.1%}")
    print(f"Median {median(times):.3f}s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--model", default=Settings().model)
    parser.add_argument("--no-context", action="store_true")
    parser.add_argument("--set", choices=["dialogues", "holdout"], default="dialogues")
    args = parser.parse_args()
    config = Settings(args.model, args.port, not args.no_context)
    print(config)
    cases = json.loads(Path(__file__).with_name(args.set + ".json").read_text(encoding="utf-8"))
    evaluate(cases, lambda text, previous: classify(text, config, previous).label)


if __name__ == "__main__":
    main()
