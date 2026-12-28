"""Evaluate exact-match predictions against an immutable reference set."""
import argparse
import json
from pathlib import Path


def index_rows(rows, value_key):
    indexed = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each row must be a JSON object")
        key = row.get("id")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Each row must have a non-empty string ID")
        if key in indexed:
            raise ValueError(f"Duplicate ID: {key}")
        value = row.get(value_key)
        if not isinstance(value, str):
            raise ValueError(f"ID {key}: {value_key} must be a string")
        indexed[key] = value
    return indexed


def load_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{path}:{number}: invalid JSON") from exc


def evaluate(references, predictions):
    expected = index_rows(references, "label")
    actual = index_rows(predictions, "prediction")
    if not expected:
        raise ValueError("Reference set must not be empty")
    unexpected = sorted(actual.keys() - expected.keys())
    if unexpected:
        raise ValueError(f"Unexpected prediction IDs: {unexpected}")
    missing = sorted(expected.keys() - actual.keys())
    incorrect = sorted(key for key in actual if actual[key] != expected[key])
    correct = len(expected) - len(missing) - len(incorrect)
    return {
        "total": len(expected),
        "correct": correct,
        "incorrect": len(incorrect),
        "missing": len(missing),
        "accuracy": correct / len(expected),
        "incorrect_ids": incorrect,
        "missing_ids": missing,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references")
    parser.add_argument("predictions")
    args = parser.parse_args()
    try:
        result = evaluate(load_jsonl(args.references), load_jsonl(args.predictions))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Evaluation failed: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
