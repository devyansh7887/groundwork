#!/bin/bash
# Run from the repository root on macOS, with the model files and offline cache populated.
set -eu
root=$PWD
out="${1:?Pass an absolute path to a new output directory}"
[[ $out == /* && ! -e $out ]]
unset GROUNDWORK_OTLP_PORT GROUNDWORK_TRACE
export GROUNDWORK_PROVIDER=local GROUNDWORK_SOLVER=structured PYTHONHASHSEED=0
export GROUNDWORK_CONTEXT=8192 GROUNDWORK_OUTPUT=384 GROUNDWORK_TEMPERATURE=0 GROUNDWORK_SEED=872
run_solver() {
  (cd backend && "$root/.venv/bin/python" -B "$root/docs/phase2/continuation/run.py" "$1" heldout "$out" --model "$model")
}
stop_server() {
  kill "$pid" 2>/dev/null || true
  wait "$pid" || true
}
for model in 7b 1.5b; do
  path=comparison/local.gguf
  if [[ $model == 7b ]]; then
    run_solver freeze
    path=phase2/qwen2.5-coder-7b-instruct-q4_k_m.gguf
  fi
  export GROUNDWORK_MODEL="qwen2.5-coder-$model-q4_k_m"
  .local/llm/llama-b13638/llama-server -m "$root/.local/llm/$path" -c 8192 -np 1 --host 127.0.0.1 --port 8089 -a "$GROUNDWORK_MODEL" --no-ui --seed 872 >"$root/.local/model-$model-$$.log" 2>&1 &
  pid=$!
  trap stop_server EXIT
  (
    while kill -0 "$pid" 2>/dev/null; do
      rss=$(ps -p "$pid" -o rss= | tr -d ' ')
      pressure=$(memory_pressure -Q | awk '/percentage/ {print $NF}')
      echo "$(date +%s) $rss $pressure"
      sleep 1
    done
  ) >"$out/$model.memory" &
  monitor=$!
  for i in {1..60}; do
    kill -0 "$pid"
    if curl -fs http://127.0.0.1:8089/health >/dev/null; then break; fi
    sleep 1
  done
  export GROUNDWORK_TRACE="$out/$model.trace.jsonl"
  run_solver run || [[ $? == 2 && -s $out/solver-$model-hybrid.jsonl ]]
  stop_server
  trap - EXIT
  wait "$monitor"
done
