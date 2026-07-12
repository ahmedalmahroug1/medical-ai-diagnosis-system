#!/usr/bin/env bash
# Unattended driver for the kb_rerank ablation: re-runs the resume-safe harness until
# BOTH modes reach 108 cases, riding out the flaky network (60s LLM timeout).
export PYTHONUTF8=1 LLM_TEMPERATURE=0 LLM_TIMEOUT_S=60
TARGET=108
for i in $(seq 1 80); do
  off=$(wc -l < kb_rerank_off_results.jsonl 2>/dev/null || echo 0)
  on=$(wc -l < kb_rerank_on_results.jsonl 2>/dev/null || echo 0)
  echo "=== driver attempt $i: off=${off}/${TARGET}  on=${on}/${TARGET} ==="
  if [ "$off" -ge "$TARGET" ] && [ "$on" -ge "$TARGET" ]; then echo "BOTH MODES DONE"; break; fi
  python run_kb_rerank_ablation.py >> kb_rerank_ablation_log.txt 2>&1
  sleep 20
done
echo "=== driver finished: off=$(wc -l < kb_rerank_off_results.jsonl) on=$(wc -l < kb_rerank_on_results.jsonl) ==="
