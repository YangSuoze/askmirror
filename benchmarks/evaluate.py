"""Run from the repo root with python -m benchmarks.evaluate. Synthetic prompts only."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from time import monotonic

from askmirror.classifier import LABELS, classify
from askmirror.cli import add_model_options, options
from askmirror.providers import ModelError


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
    parser = argparse.ArgumentParser(
        description="Synthetic evaluation. API mode may incur 2–3 requests per example."
    )
    add_model_options(parser)
    parser.set_defaults(provider="ollama")
    parser.add_argument("--set", choices=["dialogues", "holdout"], default="dialogues")
    args = parser.parse_args()
    try:
        config = options(args)
    except ValueError as exc:
        parser.error(str(exc))
    print(config)
    cases = json.loads(Path(__file__).with_name(args.set + ".json").read_text(encoding="utf-8"))
    try:
        evaluate(cases, lambda text, previous: classify(text, config, previous).label)
    except ModelError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
