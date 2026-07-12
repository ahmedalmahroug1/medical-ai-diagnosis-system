#!/usr/bin/env bash
# Unattended driver: re-runs the resume-safe open-world eval until all 108 cases are
# extracted, riding out the flaky network. Bumps the LLM timeout to 60s so slow-but-
# alive calls aren't dropped. Each python invocation skips already-done cases.
export PYTHONUTF8=1 LLM_TEMPERATURE=0 LLM_TIMEOUT_S=60
TARGET=108
for i in $(seq 1 60); do
  done=$(wc -l < kb_openworld_results.jsonl 2>/dev/null || echo 0)
  echo "=== driver attempt $i: ${done}/${TARGET} cases done ==="
  if [ "$done" -ge "$TARGET" ]; then echo "ALL ${TARGET} CASES DONE"; break; fi
  python run_kb_openworld.py >> kb_openworld_run_log.txt 2>&1
  sleep 30
done
echo "=== driver finished: $(wc -l < kb_openworld_results.jsonl) cases ==="
