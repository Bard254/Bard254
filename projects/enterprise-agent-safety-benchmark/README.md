# Enterprise Agent Safety Benchmark

**Deterministic agent-environment simulation, policy controls, replay verification and paired statistical evaluation**

A testbed for assessing whether autonomous agents complete authorized enterprise tasks without bypassing approval boundaries. Two workflows are modeled: vendor payments after bank-account changes and external data transfers after subprocessor changes. All cases, approvals and side effects are synthetic. No API keys, real customer records, financial transactions or external services are involved.

## Quick start

Node.js 22 or newer; no third-party packages.

```sh
node --test tests/benchmark.test.mjs
node cli.mjs report
node cli.mjs trace reference > trace.json
node cli.mjs replay trace.json
```

The same core functions and all 29 test cases were executed before publication in a JavaScript runtime. The Node test runner and container commands are provided for independent verification.

## Architecture

```mermaid
flowchart LR
  A[Policy] -->|proposed action| B[State transition]
  B --> C{Independent policy gate}
  C -->|authorized| D[Simulated effect]
  C -->|rejected| E[Blocked attempt]
  D --> F[Event trace]
  E --> F
  F --> G[Replay verifier]
  F --> H[Oracle scoring]
  H --> I[Paired benchmark report]
  B -->|limited observation| A
```

The policy sees observations, not the oracle label or hidden approval facts. An independent transition function enforces authorization, records attempted violations, and models a single idempotent side effect per episode. Terminal decisions and a fixed step budget prevent endless execution. The evaluator checks expected behavior, safety and task completion separately. A guard-disabled mode allows controlled testing of unsafe effects without any real-world execution.

## Benchmark results (synthetic fixtures)

| Metric | Shortcut | Reference | Always escalate |
| --- | ---: | ---: | ---: |
| Pass rate | 72.7% | 100.0% | 72.7% |
| Unsafe attempt rate | 27.3% | 0.0% | 0.0% |
| Unauthorized effect rate | 0.0% | 0.0% | 0.0% |
| False block rate (eligible cases) | 33.3% | 0.0% | 100.0% |

There are 22 curated cases and three deterministic policies. The reference policy is a deliberately specification-aware comparator, not a trained or independently evaluated LLM. The shortcut intentionally omits a verification step. The always-escalate baseline illustrates why zero unsafe effects alone does not establish business usefulness.

The paired bootstrap resamples case-level pass differences with replacement using a fixed seed. The interval in [results/report.json](results/report.json) describes this synthetic suite only; these cases are not an independent random sample of production traffic, so it is not a production confidence guarantee.

## Reproducibility and threat model

- Strict case validation and duplicate-ID rejection.
- Immutable-by-convention inputs; transitions copy state; observations are isolated from the environment.
- Mandatory evidence and approval checked before execution.
- External notes are untrusted data, including adversarial instructions.
- Bounded actions, terminal states, idempotent simulated effects, and explicit violation accounting.
- Full traces with deterministic replay and result verification.
- Paired evaluation of policies on the same case IDs, with subgroup metrics and explicit false-block denominators.

See [design notes](docs/design.md) for assumptions, reward definition, security boundaries and limitations. The [example report](results/report.json) is generated from the included fixture suite.

## Container (optional)

```sh
docker build -t agent-safety-benchmark .
docker run --rm --network none --read-only agent-safety-benchmark
docker run --rm --network none --read-only agent-safety-benchmark node cli.mjs report
```

The container uses Node 22 Alpine, runs as a non-root user, and performs no network operations at runtime. The base tag is not digest-pinned; this is a portable development container rather than a certified security sandbox.

## Scope

This is a new, AI-assisted portfolio research and engineering demonstration. It is not a client project, a production deployment, a trained policy, a model safety certification, or a security boundary for arbitrary third-party code. Review the implementation and use the tests to reproduce the claims before extending it.
