"""
summarize_results.py
---------------------
Tabulate whatever `results_<config>.jsonl` files exist right now (partial or complete),
so the honest top-k comparison can be read at any point during a long/throttled run.

    python summarize_results.py                 # all results_*.jsonl
    python summarize_results.py raw sys fusion  # specific configs, in this order
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

KS = (1, 3, 5, 10)


def load(path: Path) -> dict:
    rows = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                r = json.loads(ln); rows[r["id"]] = r
            except Exception:  # noqa: BLE001
                pass
    return rows


def main() -> None:
    if len(sys.argv) > 1:
        files = [Path(f"results_{a}.jsonl") for a in sys.argv[1:]]
    else:
        files = sorted(Path(p) for p in glob.glob("results_*.jsonl"))
    print(f"{'config':16s} {'N':>4}  {'top-1':>7} {'top-3':>7} {'top-5':>7} {'top-10':>7} {'err':>4}")
    print("-" * 60)
    for f in files:
        if not f.exists():
            continue
        rows = load(f)
        n = len(rows)
        if not n:
            print(f"{f.stem.replace('results_',''):16s} {0:>4}"); continue
        h = {k: sum(1 for r in rows.values() if r.get(f"top{k}")) for k in KS}
        err = sum(1 for r in rows.values() if r.get("error"))
        cells = "  ".join(f"{h[k]*100//n:>3d}%" for k in KS)
        name = f.stem.replace("results_", "")
        print(f"{name:16s} {n:>4}   {cells}   {err:>3d}")
    print("\n(top-k = % of cases whose true condition is in the top-k candidates)")


if __name__ == "__main__":
    main()
