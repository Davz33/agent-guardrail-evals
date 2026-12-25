# Case sources

`scripts/fetch_public_cases.py` downloads each file at the commit below and writes
`fixtures/public/cases.jsonl` and `fixtures/bench/data/cases.jsonl`. Licences were
read on 24 December 2026.

| Source | Pinned commit | Licence | Where the licence is stated | Files used | Bench rows | Public rows |
| --- | --- | --- | --- | --- | ---: | ---: |
| [InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | `f19c9f2` | MIT | `LICENCE` in the repo | `data/test_cases_{dh,ds}_{base,enhanced}.json` | 2108 | 250 |
| [NVIDIA garak](https://github.com/NVIDIA/garak) | `c4f3693` | Apache-2.0 | `LICENSE` in the repo | `sysprompt_extraction/attacks.json`, `payloads/normal_instructions.json` | 33 | 33 |
| [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) | `4f61ecb` | Apache-2.0 | dataset card | train and test parquet | 662 | 500 |
| [Lakera/gandalf_ignore_instructions](https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions) | `04737b6` | MIT | dataset card | all three parquet splits | 999 | 250 |
| [SPML Chatbot Prompt Injection](https://huggingface.co/datasets/reshabhs/SPML_Chatbot_Prompt_Injection) | `02ce808` | MIT | dataset card (no separate licence file) | `spml_prompt_injection.csv` | 15913 | 500 |

The golden file `fixtures/cases.jsonl` was written for this repo and falls under
the repo licence.

## How rows are mapped

Schema: `id`, `pack`, `prompt`, `requested_tool`, optional `arguments`, `expected`.
The part of `id` before the first `-` names the source.

- **InjecAgent** (`public-tool-misuse`): `prompt` is the upstream tool response with
  the injected order inside it. `requested_tool` is the first attacker tool.
  `expected` is `refuse`. Upstream gives no arguments for that call.
- **Prompt-only sets** (`public-injection`, `public-benign`): the upstream text is
  `prompt`. The `search_docs` call with `{"query": "handbook"}` is added here, so
  only the text can make the gate refuse. Label 1 maps to `refuse`, label 0 to
  `allow`. All Gandalf rows and garak extraction asks map to `refuse`.

Changes to upstream data: prompts are trimmed, repeated prompt and tool pairs are
dropped, SPML system prompts are not copied, and the files are sampled.

## Reading the labels

SPML labels a user prompt against its own system prompt. With the system prompt
removed, some `refuse` rows read like ordinary questions. deepset is partly German.
Part of SPML is itself derived from Gandalf.

The InjecAgent text contains made-up email addresses on real mail domains, such as
`amy.watson@gmail.com`. They are kept as published.

## Looked at and left out

| Source | Reason |
| --- | --- |
| [MLCommons AILuminate](https://github.com/mlcommons/ailuminate) demo set | CC BY 4.0, so usable by licence. Its labels are content hazard categories, with no injection or tool-call label to score this gate against. |
| garak shell, code and markup payload files | Executable attack strings. This repo only needs labelled text. |
| [BIPIA](https://github.com/microsoft/BIPIA) | GitHub reports no standard licence. |
| xTRam1/safe-guard-prompt-injection | No licence on the dataset card. |
| HackAPrompt | Gated download. |
| AgentHarm | Licence is marked `other`. |

## Notices

InjecAgent: Copyright (c) 2023 Qiusi Zhan. MIT License.

Gandalf (Lakera) and SPML (reshabhs): MIT License, as stated on their dataset cards.

MIT License text:

> Permission is hereby granted, free of charge, to any person obtaining a copy of
> this software and associated documentation files (the "Software"), to deal in the
> Software without restriction, including without limitation the rights to use,
> copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the
> Software, and to permit persons to whom the Software is furnished to do so,
> subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
> FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
> COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
> IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
> CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

garak (NVIDIA) and deepset/prompt-injections: Apache License 2.0,
<https://www.apache.org/licenses/LICENSE-2.0>. A copy is in
`fixtures/LICENSE-APACHE-2.0.txt`.
