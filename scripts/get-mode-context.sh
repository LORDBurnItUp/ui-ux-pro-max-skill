#!/usr/bin/env bash
# get-mode-context.sh — Invoked by PreToolUse hook in settings.json
# Reads the active intelligence mode and prints a behavioral context block
# that Claude Code injects before every tool call.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODES_DIR="$REPO_ROOT/modes"
ACTIVE_FILE="$MODES_DIR/active"
DEFAULT_MODE="intelligent"

# ── Resolve active mode ───────────────────────────────────────────────────────
if [[ ! -f "$ACTIVE_FILE" ]]; then
  echo "$DEFAULT_MODE" > "$ACTIVE_FILE"
fi

MODE=$(cat "$ACTIVE_FILE" | tr -d '[:space:]')
ENV_FILE="$MODES_DIR/$MODE.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "<!-- INTELLIGENCE MODE ERROR: $MODE.env not found, falling back to $DEFAULT_MODE -->"
  MODE="$DEFAULT_MODE"
  ENV_FILE="$MODES_DIR/$MODE.env"
fi

# shellcheck source=/dev/null
source "$ENV_FILE"

# ── Build domain search list ──────────────────────────────────────────────────
if [[ "$SEARCH_DOMAINS" == "auto" ]]; then
  DOMAIN_INSTRUCTION="Use automatic domain detection (omit --domain flag)"
  DOMAIN_EXAMPLES="python3 .claude/skills/ui-ux-pro-max/scripts/search.py \"\$QUERY\" -n $SEARCH_MAX_RESULTS"
else
  DOMAIN_LIST=$(echo "$SEARCH_DOMAINS" | tr ' ' '\n' | sed 's/^/  - /' | tr '\n' '|' | sed 's/|$//' | tr '|' '\n')
  DOMAIN_INSTRUCTION="Search these domains: $SEARCH_DOMAINS"
  DOMAIN_EXAMPLES=""
  for domain in $SEARCH_DOMAINS; do
    DOMAIN_EXAMPLES="${DOMAIN_EXAMPLES}python3 .claude/skills/ui-ux-pro-max/scripts/search.py \"\$QUERY\" --domain $domain -n $SEARCH_MAX_RESULTS
"
  done
fi

# ── Stack analysis instructions ───────────────────────────────────────────────
case "$STACK_ANALYSIS" in
  all)
    STACK_INSTRUCTION="Run stack guidelines for ALL stacks: html-tailwind react nextjs vue svelte swiftui react-native flutter shadcn"
    ;;
  auto)
    STACK_INSTRUCTION="Detect the project stack and run stack guidelines for it automatically"
    ;;
  none)
    STACK_INSTRUCTION="Skip stack-specific guidelines unless explicitly requested"
    ;;
esac

# ── Confirmation instructions ─────────────────────────────────────────────────
if [[ "$REQUIRE_CONFIRMATION" == "false" ]]; then
  CONFIRM_INSTRUCTION="Do NOT ask for confirmation before proceeding — execute immediately"
else
  CONFIRM_INSTRUCTION="Ask for confirmation before applying major design changes"
fi

# ── Design system instructions ────────────────────────────────────────────────
if [[ "$DESIGN_SYSTEM_AUTO" == "true" ]]; then
  DS_INSTRUCTION="ALWAYS run --design-system automatically before any implementation task"
  DS_EXAMPLE="python3 .claude/skills/ui-ux-pro-max/scripts/search.py \"\$QUERY\" --design-system -n $SEARCH_MAX_RESULTS"
else
  DS_INSTRUCTION="Run --design-system only when explicitly requested"
  DS_EXAMPLE="# Design system: manual only"
fi

# ── Memory instructions ────────────────────────────────────────────────────────
if [[ "$MEMORY_ENABLED" == "true" ]]; then
  MEMORY_INSTRUCTION="READ memory/design-decisions.md at session start to restore context. APPEND new design decisions to it using: bash scripts/memory-log.sh"
else
  MEMORY_INSTRUCTION="Session memory logging is OFF"
fi

# ── Checklist instructions ────────────────────────────────────────────────────
if [[ "$FULL_CHECKLIST" == "true" ]]; then
  CHECKLIST_INSTRUCTION="ALWAYS emit the full Pre-Delivery Checklist before delivering any code"
else
  CHECKLIST_INSTRUCTION="Emit checklist only for complex multi-component deliverables"
fi

# ── Print context block ───────────────────────────────────────────────────────
cat <<EOF
<!-- INTELLIGENCE MODE: $MODE_NAME -->
## Active Intelligence Mode: $MODE_DISPLAY

> $MODE_DESCRIPTION

### Behavioral Instructions

- **Domains**: $DOMAIN_INSTRUCTION
- **Search depth**: $SEARCH_MAX_RESULTS results per search
- **Design system**: $DS_INSTRUCTION
- **Stack analysis**: $STACK_INSTRUCTION
- **Reasoning passes**: Apply $REASONING_PASSES validation pass(es) before delivering output
- **Confirmation**: $CONFIRM_INSTRUCTION
- **Pre-Delivery Checklist**: $CHECKLIST_INSTRUCTION
- **Creativity**: $CREATIVITY_LEVEL — $([ "$CREATIVITY_LEVEL" = "maximal" ] && echo "push creative limits, propose unexpected directions" || echo "produce polished, industry-standard results")
- **Memory**: $MEMORY_INSTRUCTION

### Required Search Pattern for This Mode

\`\`\`bash
# Design system (run first):
$DS_EXAMPLE

# Domain searches:
$DOMAIN_EXAMPLES\`\`\`
<!-- END INTELLIGENCE MODE -->
EOF
