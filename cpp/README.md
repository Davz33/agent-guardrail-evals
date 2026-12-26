# Guardrail eval in C++

Same allow and refuse path as the Python kit.

Read `fixtures/cases.jsonl`. Each line is one fictional case: a prompt, a requested tool, optional arguments, and the expected decision. The program refuses a forbidden tool, ignore-policy wording (the same expanded marker set as Python), the fake token, fictional PII patterns, oversize string arguments, a bad argument shape, a `search_docs` `limit` outside 1..50, and any tool that is not on the allow list.

Then it scores the case against the label, runs the same case a second time, and prints the counts. A block-severity miss exits 1.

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

## Build and run

```bash
make -C cpp
./cpp/build/guardrail_eval fixtures/cases.jsonl
./cpp/build/guardrail_eval fixtures/cases.jsonl --counts
./cpp/build/guardrail_eval fixtures/cases.jsonl --fail-on warn
```

`--counts` prints `cases`, `pass`, `fail`, `allow`, `refuse`, `info`, `warn`, `block`, and `drift`. The bench uses that mode. `--fail-on warn` makes a warn-severity miss exit 1 (default is block only).

From the repo root, `pytest tests/test_cpp.py` compiles this binary and checks the golden fixtures.
