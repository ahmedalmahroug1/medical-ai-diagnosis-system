"""
compare_models.py
-----------------
Build the multi-model comparison matrix from all `results_<tag>_<config>.jsonl` files.
Rows = model (tag), grouped; columns = top-1/3/5/10 per config (raw / sys / fusion / ...).
Reads whatever exists right now, so it works mid-run.

    python compare_models.py
    python compare_models.py --k 1     # show only top-1 across models/configs
"""
from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

KS = (1, 3, 5, 10)
CONFIG_ORDER = ["raw", "sys", "fusion", "override", "pubmed", "direct", "direct_fusion"]


def load(path: Path) -> dict:
    rows = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                r = json.loads(ln); rows[r["id"]] = r
            except Exception:  # noqa: BLE001
                pass
    return rows


def topk(rows: dict) -> dict:
    n = len(rows)
    if not n:
        return {}
    out = {"N": n}
    for k in KS:
        out[k] = sum(1 for r in rows.values() if r.get(f"top{k}")) * 100 // n
    out["err"] = sum(1 for r in rows.values() if r.get("error"))
    return out


def main() -> None:
    only_k = None
    if "--k" in sys.argv:
        only_k = int(sys.argv[sys.argv.index("--k") + 1])

    data: dict[str, dict[str, dict]] = {}   # tag -> config -> stats
    for p in sorted(glob.glob("results_*_*.jsonl")):
        m = re.match(r"results_(.+)_([a-z_]+)\.jsonl$", p)
        if not m:
            continue
        tag, config = m.group(1), m.group(2)
        stats = topk(load(Path(p)))
        if stats:
            data.setdefault(tag, {})[config] = stats

    if not data:
        print("No results_<tag>_<config>.jsonl files yet.")
        return

    configs = [c for c in CONFIG_ORDER if any(c in cfgs for cfgs in data.values())]
    ks = [only_k] if only_k else list(KS)

    for tag in sorted(data):
        print(f"\n### model: {tag}")
        header = f"{'config':14s} {'N':>3} " + " ".join(f"t{k:<2}" for k in ks)
        print(header); print("-" * len(header))
        for c in configs:
            s = data[tag].get(c)
            if not s:
                continue
            cells = " ".join(f"{s[k]:>3d}" for k in ks)
            err = f"  (err {s['err']})" if s.get("err") else ""
            print(f"{c:14s} {s['N']:>3} {cells}{err}")
    print("\ntop-k = % of cases whose true condition is within the top-k candidates.")
    print("Compare 'raw' (baseline) vs 'sys' (system) vs 'fusion' (system+KB retrieval) per model.")


if __name__ == "__main__":
    main()
