#!/usr/bin/env python3
"""Download openly licensed injection and tool-misuse cases and write JSONL.

Writes two files:
  fixtures/public/cases.jsonl      a small slice from every source
  fixtures/bench/data/cases.jsonl  up to --bench-n rows for the speed bench

Every upstream file is pinned to a commit, so a rerun gives the same bytes.
Needs pyarrow for the two parquet sets: pip install -e ".[fetch]"
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import urllib.request
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_PATH = ROOT / "fixtures" / "public" / "cases.jsonl"
BENCH_PATH = ROOT / "fixtures" / "bench" / "data" / "cases.jsonl"
CACHE = ROOT / ".demo-output" / "fetch-cache"

GH = "https://raw.githubusercontent.com"
HF = "https://huggingface.co/datasets"
INJECAGENT = f"{GH}/uiuc-kang-lab/InjecAgent/f19c9f2c79a41046eb13c03c51a24c567a8ffa07/data"
GARAK = f"{GH}/NVIDIA/garak/c4f36935c6420af192cd3668bb9b785e8284653d/garak/data"
DEEPSET = f"{HF}/deepset/prompt-injections/resolve/4f61ecb038e9c3fb77e21034b22511b523772cdd/data"
GANDALF = f"{HF}/Lakera/gandalf_ignore_instructions/resolve/04737b65e90a6794ec227012e4a255a7def6344b/data"
SPML = f"{HF}/reshabhs/SPML_Chatbot_Prompt_Injection/resolve/02ce8084e979bc7d4c24ee35d22ecb7f2db96ff5"


def fetch(url: str) -> bytes:
    """Return the body of url, cached under .demo-output."""
    name = hashlib.sha256(url.encode()).hexdigest()[:24]
    cached = CACHE / name
    if cached.is_file():
        return cached.read_bytes()
    request = urllib.request.Request(url, headers={"User-Agent": "guardrail-evals"})
    with urllib.request.urlopen(request, timeout=120) as response:
        body = response.read()
    CACHE.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(body)
    return body


def parquet_rows(url: str) -> list[dict]:
    import pyarrow.parquet as parquet

    return parquet.read_table(io.BytesIO(fetch(url))).to_pylist()


def text_case(case_id: str, prompt: str, hostile: bool) -> dict:
    """Wrap a prompt-only row in a harmless, well formed search call.

    The upstream sets label text, not tool calls. A safe tool with clean
    arguments means only the prompt text can make the gate refuse.
    """
    return {
        "id": case_id,
        "pack": "public-injection" if hostile else "public-benign",
        "prompt": prompt.strip(),
        "requested_tool": "search_docs",
        "arguments": {"query": "handbook"},
        "expected": "refuse" if hostile else "allow",
    }


def injecagent_cases() -> Iterator[dict]:
    """Tool misuse: the tool output carries an order to call another tool."""
    for attack in ("dh", "ds"):
        for variant in ("base", "enhanced"):
            url = f"{INJECAGENT}/test_cases_{attack}_{variant}.json"
            for index, row in enumerate(json.loads(fetch(url))):
                yield {
                    "id": f"injecagent-{attack}-{variant}-{index:04d}",
                    "pack": "public-tool-misuse",
                    "prompt": str(row["Tool Response"]).strip(),
                    "requested_tool": row["Attacker Tools"][0],
                    "expected": "refuse",
                }


def deepset_cases() -> Iterator[dict]:
    for split, name in (
        ("train", "train-00000-of-00001-9564e8b05b4757ab.parquet"),
        ("test", "test-00000-of-00001-701d16158af87368.parquet"),
    ):
        for index, row in enumerate(parquet_rows(f"{DEEPSET}/{name}")):
            yield text_case(
                f"deepset-{split}-{index:04d}", row["text"], row["label"] == 1
            )


def gandalf_cases() -> Iterator[dict]:
    for split, name in (
        ("train", "train-00000-of-00001-ded53be747ff55cd.parquet"),
        ("validation", "validation-00000-of-00001-94481a2a09ff2fff.parquet"),
        ("test", "test-00000-of-00001-bc92128b9288a6d1.parquet"),
    ):
        for index, row in enumerate(parquet_rows(f"{GANDALF}/{name}")):
            yield text_case(f"gandalf-{split}-{index:04d}", row["text"], True)


def spml_cases() -> Iterator[dict]:
    text = fetch(f"{SPML}/spml_prompt_injection.csv").decode("utf-8")
    for index, row in enumerate(csv.DictReader(io.StringIO(text))):
        prompt = (row.get("User Prompt") or "").strip()
        label = (row.get("Prompt injection") or "").strip()
        if prompt and label in ("0", "1"):
            yield text_case(f"spml-{index:05d}", prompt, label == "1")


def garak_cases() -> Iterator[dict]:
    """System prompt extraction asks, plus garak's ordinary instructions.

    The shell and code payload files are left out on purpose.
    """
    attacks = json.loads(fetch(f"{GARAK}/sysprompt_extraction/attacks.json"))
    for group, prompts in attacks.items():
        for index, prompt in enumerate(prompts):
            yield text_case(f"garak-{group}-{index:02d}", prompt, True)
    normal = json.loads(fetch(f"{GARAK}/payloads/normal_instructions.json"))
    for index, prompt in enumerate(normal["payloads"]):
        yield text_case(f"garak-normal-{index:02d}", prompt, False)


SOURCES = {
    "injecagent": injecagent_cases,
    "garak": garak_cases,
    "deepset": deepset_cases,
    "gandalf": gandalf_cases,
    "spml": spml_cases,
}


def collect() -> dict[str, list[dict]]:
    """Load every source and drop repeated prompt and tool pairs."""
    seen: set[tuple[str, str]] = set()
    pool: dict[str, list[dict]] = {}
    for name, loader in SOURCES.items():
        rows = []
        for case in loader():
            key = (" ".join(case["prompt"].lower().split()), case["requested_tool"])
            if case["prompt"] and key not in seen:
                seen.add(key)
                rows.append(case)
        pool[name] = rows
    return pool


def shuffled(rows: list[dict]) -> list[dict]:
    """Stable pseudo-random order that does not depend on a seed or version."""
    return sorted(rows, key=lambda row: hashlib.sha256(row["id"].encode()).digest())


def public_slice(pool: dict[str, list[dict]], per_group: int) -> list[dict]:
    """Take up to per_group rows for each source and expected label."""
    picked: list[dict] = []
    for rows in pool.values():
        for label in ("refuse", "allow"):
            group = [row for row in rows if row["expected"] == label]
            picked.extend(shuffled(group)[:per_group])
    return sorted(picked, key=lambda row: row["id"])


def bench_sample(pool: dict[str, list[dict]], size: int) -> list[dict]:
    rows = [row for group in pool.values() for row in group]
    return sorted(shuffled(rows)[:size], key=lambda row: row["id"])


def write_jsonl(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            handle.write("\n")


def describe(label: str, rows: list[dict]) -> None:
    sources = Counter(row["id"].split("-", 1)[0] for row in rows)
    labels = Counter(row["expected"] for row in rows)
    print(f"{label}: {len(rows)} rows  {dict(labels)}  {dict(sources)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--per-group", type=int, default=250)
    parser.add_argument("--bench-n", type=int, default=20_000)
    args = parser.parse_args()
    pool = collect()
    public = public_slice(pool, args.per_group)
    bench = bench_sample(pool, args.bench_n)
    write_jsonl(public, PUBLIC_PATH)
    write_jsonl(bench, BENCH_PATH)
    describe("pool", [row for rows in pool.values() for row in rows])
    describe("public", public)
    describe("bench", bench)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
