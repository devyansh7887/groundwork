#!/bin/sh
# Preserve partial attempts on any error. Never select an external provider.
set -eu
cd "$(dirname "$0")/../backend"
export PYTHONHASHSEED=0
python_bin=${PYTHON:-python}
case "${1:-}" in
    '') export GROUNDWORK_PROVIDER=off ;;
    --generate)
        : "${GROUNDWORK_MODEL:?Set the name of the already running loopback model}"
        export GROUNDWORK_PROVIDER=local ;;
    *) echo "Expected no arguments or --generate" >&2; exit 1 ;;
esac
mkdir -p ../.local/bench
out=$(mktemp -d ../.local/bench/run.XXXXXXXX)
echo "Results in backend/$out"
export GROUNDWORK_TRACE="$out/trace.jsonl"
"$python_bin" -B -m bench.corpus
result=0
for split in pilot locked; do
    stem="$out/$split"
    "$python_bin" -B -m bench.run "$split" "$stem.jsonl" "$@"
    "$python_bin" -B -m bench.report "$split" "$stem.jsonl" --offline > "$stem.report.json" || {
        code=$?
        [ "$code" -eq 2 ] || exit "$code"
        echo "$split includes incomplete assignments or unverified drafts" >&2
        result=2
    }
    if [ "$#" -gt 0 ]; then
        "$python_bin" -B -m bench.recheck "$split" "$stem.jsonl" --lines > "$stem.git.json"
    fi
    cat "$stem.report.json"
done
"$python_bin" -B -m bench.audit locked "$out/locked.jsonl" --offline > "$out/locked.audit.json"
echo "Results in backend/$out"
exit "$result"
