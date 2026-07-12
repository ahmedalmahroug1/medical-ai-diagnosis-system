#!/usr/bin/env bash
# Unattended driver for the INTERVIEW-mode kb_rerank ablation. Re-runs the resume-safe
# harness until both off and on reach 108, riding out the flaky network. Longer LLM
# timeout because interview mode makes several calls per case.
export PYTHONUTF8=1 LLM_TEMPERATURE=0 LLM_TIMEOUT_S=60
TARGET=108
for i in $(seq 1 80); do
  off=$(wc -l < kb_rerank_interview_off_results.jsonl 2>/dev/null || echo 0)
  on=$(wc -l < kb_rerank_interview_on_results.jsonl 2>/dev/null || echo 0)
  echo "=== interview driver attempt $i: off=${off}/${TARGET}  on=${on}/${TARGET} ==="
  if [ "$off" -ge "$TARGET" ] && [ "$on" -ge "$TARGET" ]; then echo "BOTH DONE"; break; fi
  python run_kb_rerank_interview_ablation.py >> kb_rerank_interview_log.txt 2>&1
  sleep 30
done
echo "=== interview driver finished: off=$(wc -l < kb_rerank_interview_off_results.jsonl 2>/dev/null) on=$(wc -l < kb_rerank_interview_on_results.jsonl 2>/dev/null) ==="
