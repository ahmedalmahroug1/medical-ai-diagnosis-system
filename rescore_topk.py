"""
rescore_topk.py
---------------
Re-score saved Full-System top-k runs against the CURRENT synonym table, offline —
no eval re-run, no API. The candidate lists are already saved in each jsonl row, so
we only recompute the top-k hits with the (possibly expanded) DDXPLUS_SYNONYMS.

It also prints a "near-miss review" list: rejected cases whose top candidate shares
a word-stem with the expected label — these are the likely remaining synonym gaps a
human should eyeball (add a synonym only when it is unmistakably the same disease).

    python rescore_topk.py topk100_system_gpt-4o-mini_no-ragv2.jsonl topk100_system_gpt-4o-mini_no-rag.jsonl

With two files it prints both side by side (e.g. post-fix v2 vs pre-fix baseline).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from app.evaluation.benchmarks import expected_and_acceptable
from app.evaluation.metrics import condition_matches, normalize
from run_topk_100 import topk_hit, KS


def _rows(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def rescore(rows: list[dict]) -> dict[int, int]:
    """Recompute top-k hit counts using the current synonym table."""
    hits = {k: 0 for k in KS}
    for r in rows:
        expected = r.get("expected", "")
        candidates = r.get("candidates", []) or []
        acceptable = expected_and_acceptable(expected)[1]
        for k in KS:
            if topk_hit(candidates, expected, acceptable, k) > 0:
                hits[k] += 1
    return hits


def near_misses(rows: list[dict]) -> list[tuple[str, str]]:
    """Rejected cases (no top-10 hit after rescore) whose top candidate shares a
    word-stem (>=4 chars) with the expected label — likely synonym gaps to review."""
    out: list[tuple[str, str]] = []
    for r in rows:
        expected = r.get("expected", "")
        candidates = r.get("candidates", []) or []
        acceptable = expected_and_acceptable(expected)[1]
        if topk_hit(candidates, expected, acceptable, max(KS)) > 0:
            continue  # already counted somewhere in top-10
        top = candidates[0] if candidates else ""
        exp_tokens = {t[:5] for t in normalize(expected).split() if len(t) >= 4}
        cand_tokens = {t[:5] for t in normalize(top).split() if len(t) >= 4}
        if exp_tokens & cand_tokens:
            out.append((expected, top))
    return out


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]] or [
        Path("topk100_system_gpt-4o-mini_no-ragv2.jsonl"),
        Path("topk100_system_gpt-4o-mini_no-rag.jsonl"),
    ]
    paths = [p for p in paths if p.exists()]
    if not paths:
        print("No jsonl files found to re-score.")
        return

    print(f"{'file':<46} {'n':>4}  {'top-1':>9} {'top-3':>9} {'top-5':>9} {'top-10':>9}")
    print("-" * 96)
    per_file = {}
    for p in paths:
        rows = _rows(p)
        n = len(rows) or 1
        hits = rescore(rows)
        per_file[p.name] = (rows, hits, n)
        cols = "  ".join(f"{hits[k]:>2}/{n} {hits[k]*100//n:>3}%" for k in KS)
        print(f"{p.name:<46} {n:>4}  {cols}")

    # Near-miss review (for the first / primary file)
    primary = paths[0]
    rows, _, _ = per_file[primary.name]
    nm = near_misses(rows)
    print(f"\nNear-miss review for {primary.name} ({len(nm)} cases — eyeball for synonym gaps):")
    if not nm:
        print("  (none — no rejected case's top candidate shares a stem with its label)")
    for expected, top in nm:
        print(f"  expected: {expected:<34} got: {top}")


if __name__ == "__main__":
    main()
