"""
compile_results.py
------------------
Compile EVERY experiment run in this project into one report: a master summary
table (top-1/3/5/10 per system) and a case-by-case rank matrix (at what rank each
system found the true diagnosis, per DDXPlus case). Writes RESULTS_SUMMARY.md.

All scoring uses the current lenient matcher + synonym table, so every column is
comparable. Two case sets: the 108-case full system/LLM set (per_pathology=3) and
the 36-case Infermedica adult subset (per_pathology=1).

    set PYTHONUTF8=1
    python compile_results.py
"""
from __future__ import annotations

import json
from pathlib import Path

import sys
sys.path.insert(0, ".")
from app.evaluation.benchmarks import load_ddxplus, expected_and_acceptable
from app.evaluation.metrics import condition_matches

KS = (1, 3, 5, 10)

# label -> (file, case-set)   set: "108" full, "36" infermedica adult
SYSTEMS = [
    ("Direct LLM gpt-4o",        "topk100_direct_gpt4o.jsonl",                  "108"),
    ("Direct LLM gpt-4o-mini",   "topk100_direct_gpt4omini.jsonl",             "108"),
    ("System DIRECT (no-RAG)",   "topk100_system_direct.jsonl",                "108"),
    ("System DIRECT + RAG",      "topk100_system_direct_rag.jsonl",            "108"),
    ("System INTERVIEW v2",      "topk100_system_gpt-4o-mini_no-ragv2.jsonl",  "108"),
    ("System INTERVIEW pre-fix", "topk100_system_gpt-4o-mini_no-rag.jsonl",    "108"),
    ("System INTERVIEW v3*",     "topk100_system_gpt-4o-mini_no-ragv3.jsonl",  "108"),
    ("Curated-KB closed-36",     "kb_curated_results.jsonl",                   "108"),
    ("Curated-KB open-world",    "kb_openworld_results.jsonl",                 "108"),
    ("Infermedica DIRECT",       "infermedica_results.jsonl",                  "36"),
    ("Infermedica INTERACTIVE",  "infermedica_interactive_results.jsonl",      "36"),
]

# Compact column headers for the per-case matrix (108-set systems, in order)
MATRIX_COLS = [
    ("D4o",  "topk100_direct_gpt4o.jsonl"),
    ("D4m",  "topk100_direct_gpt4omini.jsonl"),
    ("SDir", "topk100_system_direct.jsonl"),
    ("SRAG", "topk100_system_direct_rag.jsonl"),
    ("SInt", "topk100_system_gpt-4o-mini_no-ragv2.jsonl"),
    ("KB",   "kb_curated_results.jsonl"),
    ("KBow", "kb_openworld_results.jsonl"),
]


def _rows(path):
    p = Path(path)
    if not p.exists():
        return None
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _by_id(rows):
    return {r["id"]: r for r in rows} if rows else {}


def _rank(cands, expected, acc):
    for i, c in enumerate(cands or [], 1):
        if condition_matches(c, expected, acc):
            return i
    return 0  # miss


def _topk_from_file(path):
    rows = _rows(path)
    if not rows:
        return None, 0
    ev = [r for r in rows if not r.get("excluded")]
    hits = {k: 0 for k in KS}
    for r in ev:
        acc = expected_and_acceptable(r["expected"])[1]
        rk = _rank(r.get("candidates"), r["expected"], acc)
        for k in KS:
            if 0 < rk <= k:
                hits[k] += 1
    return hits, len(ev)


def main():
    out = ["# CDSS — Compiled Experiment Results", ""]
    out.append("All columns scored with the same lenient matcher + synonym table. "
               "`*` = run still in progress at compile time.")
    out.append("")

    # ── 1. Master summary ────────────────────────────────────────────────────
    out.append("## 1. Master summary (top-k accuracy)")
    out.append("")
    out.append("| System | mode | n | top-1 | top-3 | top-5 | top-10 |")
    out.append("|---|---|--:|--:|--:|--:|--:|")
    modes = {"Direct LLM gpt-4o": "open-book", "Direct LLM gpt-4o-mini": "open-book",
             "System DIRECT (no-RAG)": "open-book", "System DIRECT + RAG": "open-book+RAG",
             "System INTERVIEW v2": "interview", "System INTERVIEW pre-fix": "interview",
             "System INTERVIEW v3*": "interview", "Curated-KB closed-36": "KB+Bayes (36)",
             "Curated-KB open-world": "KB+Bayes (158)",
             "Infermedica DIRECT": "open-book", "Infermedica INTERACTIVE": "interview"}
    for label, f, _set in SYSTEMS:
        hits, n = _topk_from_file(f)
        if hits is None:
            out.append(f"| {label} | {modes[label]} | – | (no file) | | | |")
            continue
        cells = " | ".join(f"{hits[k]*100//(n or 1)}%" for k in KS)
        out.append(f"| {label} | {modes[label]} | {n} | {cells} |")
    out.append("")
    out.append("> Note: Infermedica rows are on the 36-case per_pathology=1 adult subset, "
               "NOT the 108 set — compare them only to each other / to a same-subset re-score.")
    out.append("")

    # ── 2. Case-by-case rank matrix (108 set) ────────────────────────────────
    vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
    col_data = {h: _by_id(_rows(f)) for h, f in MATRIX_COLS}
    out.append("## 2. Case-by-case rank matrix (108-case set)")
    out.append("")
    out.append("Cell = rank at which the system placed the true diagnosis "
               "(`1`=top-1 … `10`; `.`=missed/not in top-10; `-`=not run).")
    out.append("Legend: D4o=Direct gpt-4o, D4m=Direct gpt-4o-mini, SDir=System direct no-RAG, "
               "SRAG=System direct+RAG, SInt=System interview v2, KB=Curated-KB closed-36, "
               "KBow=Curated-KB open-world (158 diseases).")
    out.append("")
    header = "| # | Expected | " + " | ".join(h for h, _ in MATRIX_COLS) + " |"
    out.append(header)
    out.append("|--:|---|" + "|".join([":-:"] * len(MATRIX_COLS)) + "|")

    tallies = {h: {k: 0 for k in KS} for h, _ in MATRIX_COLS}
    counts = {h: 0 for h, _ in MATRIX_COLS}
    for i, v in enumerate(vigs, 1):
        acc = expected_and_acceptable(v.expected_condition)[1]
        cells = []
        for h, _ in MATRIX_COLS:
            r = col_data[h].get(v.id)
            if r is None:
                cells.append("-")
                continue
            counts[h] += 1
            rk = _rank(r.get("candidates"), v.expected_condition, acc)
            cells.append(str(rk) if 0 < rk <= 10 else ".")
            for k in KS:
                if 0 < rk <= k:
                    tallies[h][k] += 1
        exp = v.expected_condition[:26]
        out.append(f"| {i} | {exp} | " + " | ".join(cells) + " |")

    # totals row
    tot = []
    for h, _ in MATRIX_COLS:
        n = counts[h] or 1
        tot.append(f"{tallies[h][1]*100//n}/{tallies[h][10]*100//n}")
    out.append(f"| — | **top1%/top10% (n varies)** | " + " | ".join(tot) + " |")
    out.append("")

    Path("RESULTS_SUMMARY.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out[:40]))
    print(f"\n... full report ({len(vigs)} case rows) written to RESULTS_SUMMARY.md")


if __name__ == "__main__":
    main()
