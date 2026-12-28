# AI Model Evaluation

A compact, dependency-free Python demonstration of reference-label evaluation. It measures exact-match accuracy while making missing predictions explicit, rejecting duplicate IDs and refusing unexpected prediction IDs. It uses synthetic examples, not private client data or results from a production model.

## Run

Requires Python 3.10 or newer. From this project directory:

```sh
python evaluate.py examples/references.jsonl examples/predictions.jsonl
python -m unittest discover -s tests -v
```

Each JSONL input contains one object per line. Reference rows have `id` and `label`; prediction rows have `id` and `prediction`. IDs must be unique non-empty strings; labels and predictions are strings.

## Scoring policy

The denominator is the complete reference set. Missing predictions count as incorrect; their IDs are reported. Extra IDs and duplicates fail validation rather than silently changing the evaluation population. Empty reference sets are rejected. Exact matching is case-sensitive and deliberately does not assess open-ended reasoning or semantic correctness.

The supplied examples produce 50% accuracy: two correct, one incorrect, one missing across four references.

## Project structure

- `evaluate.py`: JSONL loading, validation, scoring and command-line entry point.
- `examples/`: synthetic input files.
- `tests/`: nine deterministic tests covering accuracy and invalid inputs.
- `.gitignore`: excludes local Python artifacts.

## Limitations

This is a new AI-assisted portfolio demonstration, not a claim of previous production work. Extend it with task-specific rubrics, independent evaluator calibration and uncertainty reporting as needed. The example score is a test fixture, not the measured performance of a real model.
