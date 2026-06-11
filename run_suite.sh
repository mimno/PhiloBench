#!/usr/bin/env bash
# run_suite.sh — run PhiloBench against each model in sequence, then compare.
#
# Usage:
#   ./run_suite.sh                        # run all models defined below
#   ./run_suite.sh --no-compare           # skip comparison at the end
#   ./run_suite.sh --concurrency 2        # override concurrency (default 1)
#   ./run_suite.sh --timeout 300          # override per-request timeout (default 600)
#
# --resume is passed to every model run. For models that have never run it is a
# no-op (no prior file found). For models that have run before it skips already-
# completed tasks and only runs passages that are new since the last run.

set -euo pipefail

# ── Model list ──────────────────────────────────────────────────────────────
MODELS=(
    "gemma4:12b"
    "llama3.1:latest"
    "mistral:7b"
    "olmo-3:7b"
    "qwen3.5:latest"
    "gemma3:4b"
    "gemma4:e4b"
    "gemma4:31b"
)

# ── Defaults ─────────────────────────────────────────────────────────────────
CONCURRENCY=1
TIMEOUT=600
RUN_COMPARE=true

# ── Argument parsing ──────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-compare)   RUN_COMPARE=false; shift ;;
        --concurrency)  CONCURRENCY="$2"; shift 2 ;;
        --timeout)      TIMEOUT="$2"; shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

# ── Helpers ───────────────────────────────────────────────────────────────────
log() { echo "[$(date '+%H:%M:%S')] $*"; }

# ── Main ──────────────────────────────────────────────────────────────────────
SUCCEEDED=()
FAILED=()

log "Starting PhiloBench suite: ${#MODELS[@]} model(s)"
log "Settings: concurrency=${CONCURRENCY}, timeout=${TIMEOUT}s"
echo

for MODEL in "${MODELS[@]}"; do
    log "━━━ $MODEL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # Pull model if not already present
    if ! ollama list | awk '{print $1}' | grep -qx "$MODEL"; then
        log "Pulling $MODEL ..."
        if ! ollama pull "$MODEL"; then
            log "ERROR: failed to pull $MODEL — skipping"
            FAILED+=("$MODEL")
            echo
            continue
        fi
    fi

    log "Running benchmark for $MODEL ..."
    START=$(date +%s)

    if uv run scripts/run_bench.py \
            --model "$MODEL" \
            --concurrency "$CONCURRENCY" \
            --timeout "$TIMEOUT" \
            --resume; then
        END=$(date +%s)
        ELAPSED=$(( END - START ))
        log "✓ $MODEL completed in $(( ELAPSED / 60 ))m $(( ELAPSED % 60 ))s"
        SUCCEEDED+=("$MODEL")
    else
        log "✗ $MODEL failed"
        FAILED+=("$MODEL")
    fi
    echo
done

# ── Summary ───────────────────────────────────────────────────────────────────
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
log "Suite complete."
log "Succeeded (${#SUCCEEDED[@]}): ${SUCCEEDED[*]:-none}"
log "Failed    (${#FAILED[@]}):    ${FAILED[*]:-none}"
echo

# ── Comparison ────────────────────────────────────────────────────────────────
if [[ "$RUN_COMPARE" == true && ${#SUCCEEDED[@]} -ge 2 ]]; then
    log "Generating comparison for: ${SUCCEEDED[*]}"
    uv run scripts/run_bench.py --compare "${SUCCEEDED[@]}"
elif [[ "$RUN_COMPARE" == true && ${#SUCCEEDED[@]} -lt 2 ]]; then
    log "Fewer than 2 models succeeded — skipping comparison."
fi
