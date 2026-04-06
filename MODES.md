# Intelligence Modes

Switch between 7 behavioral modes that control how the UI/UX Pro Max skill searches, reasons, and delivers results in Claude Code.

## Quick Start

```bash
# See the current active mode
bash scripts/set-mode.sh

# Switch to a mode
bash scripts/set-mode.sh god
bash scripts/set-mode.sh intelligent
bash scripts/set-mode.sh enhanced-memory

# Verify the mode context output (what Claude sees)
bash scripts/get-mode-context.sh
```

After switching, restart your Claude Code session.

---

## Mode Reference

| Mode | Search | Auto-Execute | Memory | Reasoning | Creativity | Best For |
|---|---|---|---|---|---|---|
| `aggressive` | 5 results, 3 domains | No | No | 1 pass | Maximal | Bold, boundary-pushing designs |
| `intelligent` | 5 results, all domains | No | No | 2 passes | Balanced | Default deep analysis |
| `automated` | 3 results, auto | Yes | No | 1 pass | Balanced | Batch work, no interruptions |
| `god` | 10 results, all domains | Yes | No | 3 passes | Maximal | Maximum everything |
| `enhanced-memory` | 3 results, auto | No | Yes | 1 pass | Balanced | Long projects, context persistence |
| `super-intelligent` | 7 results, all domains | No | No | 3 passes | Balanced | Critical deliverables |
| `heavy` | 10 results, all domains | Yes | No | 2 passes | Balanced | Exhaustive analysis, full stack |

---

## Mode Descriptions

### Aggressive Mode
Focuses on style, product, and color domains only. Pushes creative limits — expects bold, unexpected design directions. No auto-execution. Good when you want creative inspiration over comprehensive analysis.

```bash
bash scripts/set-mode.sh aggressive
```

### Intelligent Mode *(default)*
Searches all 9 domains, runs 2 reasoning passes, always generates a design system. Balanced creativity. The right mode for most design tasks.

```bash
bash scripts/set-mode.sh intelligent
```

### Automated Mode
Skips confirmation prompts — executes immediately. Auto-detects relevant domains, auto-generates design systems. Use for batch processing or when you trust the output and don't want interruptions.

```bash
bash scripts/set-mode.sh automated
```

### God Mode
Everything at 11. 10 results per domain, all 9 domains, all stacks analyzed, 3 reasoning passes, maximal creativity, no confirmation prompts. Use when you need the absolute best output with no constraints.

```bash
bash scripts/set-mode.sh god
```

### Enhanced Memory Mode
Persists design decisions to `memory/design-decisions.md` across sessions. Claude reads this file at session start to restore project context. Use for long-running projects where continuity matters.

```bash
bash scripts/set-mode.sh enhanced-memory

# View accumulated design decisions
cat memory/design-decisions.md
```

### Super Intelligent Mode
3 reasoning passes, all domains, 7 results per search, full stack analysis. No auto-execution — still asks for confirmation. Use for high-stakes deliverables where you want maximum reasoning with human oversight.

```bash
bash scripts/set-mode.sh super-intelligent
```

### Heavy Mode
Maximum search depth (10 results), all domains, all stacks, 2 passes, no confirmation prompts. Similar to God Mode but balanced creativity instead of maximal. Use for exhaustive analysis without the avant-garde design push.

```bash
bash scripts/set-mode.sh heavy
```

---

## How It Works

```
Claude Code session starts
        │
        ▼
PreToolUse hook fires (before every tool call)
        │
        ▼
scripts/get-mode-context.sh runs
  → reads modes/active
  → sources modes/<mode>.env
  → prints behavioral instruction block
        │
        ▼
Claude receives the instruction block as context
  → knows search depth, domains, confirmation policy,
    reasoning passes, creativity level, memory state
        │
        ▼
PostToolUse / Stop hooks fire
  → scripts/memory-log.sh runs
  → if MEMORY_ENABLED=true: appends to memory/design-decisions.md
  → otherwise: exits immediately (no overhead)
```

### Files

| File | Purpose |
|---|---|
| `modes/active` | Single-line state file with the active mode name |
| `modes/<mode>.env` | Sourceable shell config for each mode |
| `scripts/set-mode.sh` | User-facing mode switcher |
| `scripts/get-mode-context.sh` | Hook script — prints mode context for Claude |
| `scripts/memory-log.sh` | Hook script — appends to memory log (Enhanced Memory only) |
| `.claude/settings.json` | Claude Code hook wiring |
| `memory/design-decisions.md` | Accumulated design decisions (Enhanced Memory Mode) |
| `memory/archive/` | Auto-archived memory files when log exceeds 500 lines |

---

## Switching Modes Mid-Project

You can switch modes at any time. The new mode takes effect at the next Claude Code session start (because the hook fires fresh each session).

```bash
# Start with intelligent for analysis
bash scripts/set-mode.sh intelligent

# Switch to god for final implementation
bash scripts/set-mode.sh god

# Switch to enhanced-memory to persist the result
bash scripts/set-mode.sh enhanced-memory
```

---

## Resetting to Default

```bash
echo "intelligent" > modes/active
```
