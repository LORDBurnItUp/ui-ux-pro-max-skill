#!/usr/bin/env bash
# memory-log.sh — Appends design session entries to memory/design-decisions.md
# Invoked by PostToolUse and Stop hooks in settings.json
# No-op unless Enhanced Memory Mode is active (MEMORY_ENABLED=true)
# Usage: bash scripts/memory-log.sh <event>   e.g. PostToolUse | Stop

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODES_DIR="$REPO_ROOT/modes"
ACTIVE_FILE="$MODES_DIR/active"
EVENT="${1:-unknown}"
MAX_LINES=500

# ── Resolve active mode ───────────────────────────────────────────────────────
if [[ ! -f "$ACTIVE_FILE" ]]; then
  exit 0
fi

MODE=$(cat "$ACTIVE_FILE" | tr -d '[:space:]')
ENV_FILE="$MODES_DIR/$MODE.env"

if [[ ! -f "$ENV_FILE" ]]; then
  exit 0
fi

# shellcheck source=/dev/null
source "$ENV_FILE"

# ── Exit immediately if memory is not enabled ─────────────────────────────────
if [[ "${MEMORY_ENABLED:-false}" != "true" ]]; then
  exit 0
fi

# ── Prepare memory file ───────────────────────────────────────────────────────
MEMORY_PATH="$REPO_ROOT/$MEMORY_FILE"
MEMORY_DIR="$(dirname "$MEMORY_PATH")"

mkdir -p "$MEMORY_DIR"

if [[ ! -f "$MEMORY_PATH" ]]; then
  cat > "$MEMORY_PATH" <<'HEADER'
# Design Decision Memory Log

This file is maintained automatically when Enhanced Memory Mode is active.
Claude reads this file at session start to restore design context.

---

HEADER
fi

# ── Append session entry ──────────────────────────────────────────────────────
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || date +"%Y-%m-%dT%H:%M:%SZ")

if [[ "$EVENT" == "Stop" ]]; then
  cat >> "$MEMORY_PATH" <<ENTRY

## Session Boundary: $TIMESTAMP | Mode: $MODE_DISPLAY

---
ENTRY
else
  # PostToolUse — capture any stdin passed by the hook
  TOOL_OUTPUT=""
  if [[ -t 0 ]]; then
    TOOL_OUTPUT="(no output captured)"
  else
    TOOL_OUTPUT=$(head -c 1000 || true)
  fi

  cat >> "$MEMORY_PATH" <<ENTRY

## $TIMESTAMP | $MODE_DISPLAY | Event: $EVENT

\`\`\`
$TOOL_OUTPUT
\`\`\`

ENTRY
fi

# ── Cap file size to MAX_LINES ────────────────────────────────────────────────
CURRENT_LINES=$(wc -l < "$MEMORY_PATH")
if (( CURRENT_LINES > MAX_LINES )); then
  ARCHIVE_DIR="$MEMORY_DIR/archive"
  mkdir -p "$ARCHIVE_DIR"
  ARCHIVE_FILE="$ARCHIVE_DIR/design-decisions-$(date -u +%Y%m%d-%H%M%S).md"
  cp "$MEMORY_PATH" "$ARCHIVE_FILE"
  # Keep only the last MAX_LINES lines
  tail -n "$MAX_LINES" "$MEMORY_PATH" > "$MEMORY_PATH.tmp"
  mv "$MEMORY_PATH.tmp" "$MEMORY_PATH"
fi
