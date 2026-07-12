"""
scratch_check_leak.py
---------------------
Check if the expected diagnosis leaks into the input data sent to the LLM.
"""
import sys, json
sys.path.insert(0, ".")
from app.evaluation.benchmarks import load_ddxplus

vigs = load_ddxplus("ddxplus", per_pathology=3, seed=0, non_emergent_only=True)
by_id = {v.id: v for v in vigs}

# Load all rows
rows = []
with open("topk100_direct_gpt4o.jsonl") as f:
    for line in f:
        rows.append(json.loads(line.strip()))

print("=== Leak check: is expected diagnosis present in chief_complaint or case_description? ===\n")
leak_count = 0
total_correct = 0

for r in rows:
    if not r.get("top1"):
        continue
    total_correct += 1
    v = by_id.get(r["id"])
    if not v:
        continue
    cond = v.expected_condition.lower()
    cc = (v.chief_complaint or "").lower()
    desc = (v.case_description or "").lower()

    in_cc = cond in cc
    in_desc = cond in desc

    if in_cc or in_desc:
        leak_count += 1
        tag = "LEAK"
    else:
        tag = "OK"

    print(f"[{tag}] {v.expected_condition}")
    if in_cc:
        print(f"  !! chief_complaint: {v.chief_complaint[:120]}")
    if in_desc:
        print(f"  !! case_description snippet: {v.case_description[:200]}")
    if not (in_cc or in_desc):
        print(f"     CC: {v.chief_complaint[:100]}")

print(f"\n--- Summary ---")
print(f"Correct top-1: {total_correct}/108")
print(f"Of those, diagnosis leaked in input: {leak_count}/{total_correct}")
print(f"Clean correct (no leak): {total_correct - leak_count}/{total_correct}")

# Also check: does chief_complaint contain the exact DDXPlus pathology label?
print("\n=== Broader check: any case where chief_complaint == expected_condition? ===")
for v in vigs:
    if v.expected_condition.lower() in (v.chief_complaint or "").lower():
        print(f"  MATCH: {v.id} | expected={v.expected_condition} | CC={v.chief_complaint[:80]}")
