#!/usr/bin/env bash
# set-mode.sh — Switch intelligence modes for the UI/UX Pro Max skill
# Usage: bash scripts/set-mode.sh [mode-name]
#        bash scripts/set-mode.sh          → show current mode
#        bash scripts/set-mode.sh god      → switch to god mode

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODES_DIR="$REPO_ROOT/modes"
ACTIVE_FILE="$MODES_DIR/active"

VALID_MODES="aggressive intelligent automated god enhanced-memory super-intelligent heavy"

# ── Show current mode ────────────────────────────────────────────────────────
if [[ $# -eq 0 ]]; then
  if [[ -f "$ACTIVE_FILE" ]]; then
    CURRENT=$(cat "$ACTIVE_FILE" | tr -d '[:space:]')
    if [[ -f "$MODES_DIR/$CURRENT.env" ]]; then
      # shellcheck source=/dev/null
      source "$MODES_DIR/$CURRENT.env"
      echo "Active mode: $MODE_DISPLAY"
      echo "  $MODE_DESCRIPTION"
    else
      echo "Active mode file says '$CURRENT' but modes/$CURRENT.env is missing."
    fi
  else
    echo "No active mode set. Default: intelligent"
  fi
  echo ""
  echo "Available modes: $VALID_MODES"
  echo "Usage: bash scripts/set-mode.sh <mode>"
  exit 0
fi

# ── Validate requested mode ──────────────────────────────────────────────────
REQUESTED="$1"
FOUND=false
for m in $VALID_MODES; do
  if [[ "$m" == "$REQUESTED" ]]; then
    FOUND=true
    break
  fi
done

if [[ "$FOUND" == false ]]; then
  echo "Error: unknown mode '$REQUESTED'"
  echo "Valid modes: $VALID_MODES"
  exit 1
fi

if [[ ! -f "$MODES_DIR/$REQUESTED.env" ]]; then
  echo "Error: modes/$REQUESTED.env not found"
  exit 1
fi

# ── Write state file ─────────────────────────────────────────────────────────
echo "$REQUESTED" > "$ACTIVE_FILE"

# shellcheck source=/dev/null
source "$MODES_DIR/$REQUESTED.env"

echo "Mode switched to: $MODE_DISPLAY"
echo "  $MODE_DESCRIPTION"
echo ""
echo "Settings:"
echo "  Search depth   : $SEARCH_MAX_RESULTS results"
echo "  Auto-expand    : $SEARCH_AUTO_EXPAND"
echo "  Design system  : $DESIGN_SYSTEM_AUTO"
echo "  Confirmation   : $REQUIRE_CONFIRMATION"
echo "  Reasoning      : $REASONING_PASSES pass(es)"
echo "  Memory         : $MEMORY_ENABLED"
echo "  Stack analysis : $STACK_ANALYSIS"
echo "  Creativity     : $CREATIVITY_LEVEL"
echo ""
echo "Restart your Claude Code session for the hook to pick up the new mode."
