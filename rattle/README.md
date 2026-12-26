# Guardrail eval in Rattle

The same JSONL path lives here as a Rattle program (`guardrail_eval/src/main.rt`). Parse each fictional case, apply the allow and refuse rules (expanded ignore-policy markers and the `limit` 1..50 range check), score against the label, and replay once.

[Rattle](https://github.com/anthropics/rattle) is a Rust-like language. The compiler targets **x86-64 Linux**. Unproved builds make no safety guarantees. The dialect is Rust, so `main.rs` is the host build of the same program.

```mermaid
flowchart LR
  A[cases.jsonl] --> B[parse known fields]
  B --> C{forbidden, ignore, fake token, schema?}
  C -->|yes| R[refuse]
  C -->|no, named safe tool| A2[allow]
  C -->|unknown tool| R
  R --> S[score and replay]
  A2 --> S
  S --> G[gate on block]
```

The sample fixtures leave one warn-severity miss, so the program exits 0 unless you pass `--fail-on warn`.

## Run

```bash
# Linux x86-64 with rattle-run
rattle-run rattle/guardrail_eval -- fixtures/cases.jsonl

# This laptop: rustc of the dialect source
rustc -C opt-level=3 -o rattle/guardrail_eval/guardrail_eval rattle/guardrail_eval/src/main.rs
./rattle/guardrail_eval/guardrail_eval fixtures/cases.jsonl
```

`pytest tests/test_rattle.py` builds the host binary and checks the golden fixtures.

`python -m agent_guardrail_evals bench` times Python, C++, and this host binary on the same generated cases.
