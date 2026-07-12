#!/usr/bin/env bash
# Unattended driver: re-runs the resume-safe gpt-5.4 raw-interview test until all 36
# cases are done, riding out the flaky network. 60s LLM timeout.
export PYTHONUTF8=1 LLM_TEMPERATURE=0 LLM_TIMEOUT_S=60
TARGET=36
for i in $(seq 1 60); do
  done=$(wc -l < llm_interview_gpt5_results.jsonl 2>/dev/null || echo 0)
  echo "=== driver attempt $i: ${done}/${TARGET} done ==="
  if [ "$done" -ge "$TARGET" ]; then echo "ALL ${TARGET} DONE"; break; fi
  python run_llm_interview36_gpt5.py >> llm_interview_gpt5_log.txt 2>&1
  sleep 15
done
echo "=== driver finished: $(wc -l < llm_interview_gpt5_results.jsonl 2>/dev/null || echo 0) cases ==="
