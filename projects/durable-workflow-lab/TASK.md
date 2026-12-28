# Engineering exercise: repair retry identity

## Problem

The included defective comparator uses an attempt-specific key for a logical provider operation. Under an ambiguous timeout or crash, a subsequent worker performs the same operation twice.

## Acceptance criteria

1. A lost response after provider commit must not produce a second effect.
2. A worker crash before local acknowledgment must recover after lease expiry.
3. A stale worker cannot complete or retry a job it no longer owns.
4. Conflicting payloads under the same logical identity must be rejected.
5. Concurrent workers cannot acquire the same live lease or duplicate a provider effect.
6. The reference evaluator and automated tests must pass; the deliberately defective comparator must fail the two fault scenarios.

The behavioral checks inspect durable state as well as return values. Do not change the oracle to make a broken implementation pass. All fixtures and tests are public; this is not a hidden or contamination-resistant RL benchmark.
