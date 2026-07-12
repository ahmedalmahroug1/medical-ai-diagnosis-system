#!/usr/bin/env bash
# Unattended driver: re-runs the resume-safe LLM-interview + strong-KB test until all
# 108 cases are done, riding out the flaky network. 60s LLM timeout; each invocation
# skips already-done cases.
export PYTHONUTF8=1 LLM_TEMPERATURE=0 LLM_TIMEOUT_S=60
TARGET=108
for i in $(seq 1 60); do
  done=$(wc -l < llm_interview_kb_results.jsonl 2>/dev/null || echo 0)
  echo "=== driver attempt $i: ${done}/${TARGET} done ==="
  if [ "$done" -ge "$TARGET" ]; then echo "ALL ${TARGET} DONE"; break; fi
  python run_llm_interview_kb.py >> llm_interview_kb_log.txt 2>&1
  sleep 20
done
echo "=== driver finished: $(wc -l < llm_interview_kb_results.jsonl 2>/dev/null || echo 0) cases ==="
