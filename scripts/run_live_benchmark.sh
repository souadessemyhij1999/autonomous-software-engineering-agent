#!/usr/bin/env bash
# Run the real-model benchmark with a local Ollama model (macOS / Linux).
#
#   MODEL=qwen2.5-coder:7b REPEATS=1 ./scripts/run_live_benchmark.sh
#   QUICK=1 ./scripts/run_live_benchmark.sh      # 5 tasks, for a first try
#
# Safe to stop with Ctrl+C and start again: finished runs are kept and skipped.
set -euo pipefail

MODEL="${MODEL:-qwen2.5-coder:7b}"
REPEATS="${REPEATS:-1}"
SANDBOX="${SANDBOX:-}"
SLUG="$(echo "$MODEL" | tr ':/' '--')"
OUT="results/runs/ollama-${SLUG}"
TASKS=""
if [[ "${QUICK:-0}" == "1" ]]; then
  TASKS="--tasks temperature,discount,parse_duration,washer_fsm,error_log"
  OUT="${OUT}-quick"
fi

cd "$(dirname "$0")/.."

echo "== 1/4 Checking Ollama, the model and the benchmark lock"
tdd-agent doctor --model "$MODEL" || { echo "Fix the items above, then run this script again."; exit 1; }
if [[ -z "$SANDBOX" ]]; then
  if docker image inspect tdd-agent-runner:local >/dev/null 2>&1; then SANDBOX=docker; else SANDBOX=local; fi
fi
echo "   sandbox: $SANDBOX"

echo "== 2/4 Workflows A, B and C (the agent sees acceptance-test failures)"
tdd-agent bench --backend ollama --model "$MODEL" --workflows A,B,C --repeats "$REPEATS" \
  --sandbox "$SANDBOX" --out "$OUT" $TASKS

echo "== 3/4 Workflows B and C held out (the agent only sees its own tests)"
tdd-agent bench --backend ollama --model "$MODEL" --workflows B,C --feedback heldout --repeats "$REPEATS" \
  --sandbox "$SANDBOX" --out "$OUT" $TASKS

echo "== 4/4 Test Designer: how many broken references do the model's tests catch?"
tdd-agent eval-tests --backend ollama --model "$MODEL" --out "$OUT/test_designer_eval.json" $TASKS

tdd-agent report "$OUT" > /dev/null
ZIP="results/live-results-${SLUG}.zip"
python - "$OUT" "$ZIP" <<'PY'
import sys, zipfile, pathlib
out, zip_path = pathlib.Path(sys.argv[1]), sys.argv[2]
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(out.rglob("*")):
        if f.is_file():
            z.write(f, f.relative_to(out.parent))
print(f"Bundled {zip_path}")
PY
echo "Done. Open $OUT/report.html, and send $ZIP back so the README can be updated."
