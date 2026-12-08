#!/usr/bin/env bash
set -euo pipefail

# TBRN-OPENCODE installer.
# Non-destructive: dry-run, timestamped backups, explicit confirmation.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_DIR="${HOME}/.config/opencode"
BIN_DIR="${HOME}/.local/bin"

DRY_RUN=false
FORCE=false

usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Install the TBRN-OPENCODE config into OpenCode.

OPTIONS:
  --dry-run          List every change without writing
  --force            Skip the confirmation prompt
  --config-dir DIR   Target config directory (default: ~/.config/opencode)
  -h, --help         Show this help

EXAMPLES:
  $(basename "$0") --dry-run
  $(basename "$0") --config-dir /custom/opencode

WHAT IT WRITES:
  <config>/opencode.json, chains.json, AGENTS.md
  <config>/agents/*.md          55 generated agents
  <config>/plugins/*.js         archive and finish notification
  <config>/lib/*.py, *.sh       ladder, health, logging, budget, generator
  <config>/skills/*             tbrn and stop-slop
  ~/.local/bin/                  wrappers and plugin helper scripts

Existing files are backed up as <file>.bak.<timestamp>.
Credentials and ~/.local/share/opencode/auth.json are never touched.
EOF
}

log()  { echo "[install] $*"; }
warn() { echo "[install] WARNING: $*" >&2; }
err()  { echo "[install] ERROR: $*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)    DRY_RUN=true; shift ;;
    --force)      FORCE=true; shift ;;
    --config-dir) CONFIG_DIR="${2:?--config-dir needs a value}"; shift 2 ;;
    -h|--help)    usage; exit 0 ;;
    *) err "Unknown option: $1" ;;
  esac
done

# ── Source files ────────────────────────────────────────────────────────────
CONFIG_FILES=(
  "config/live/opencode.json:opencode.json"
  "config/live/chains.json:chains.json"
  "config/live/AGENTS.md:AGENTS.md"
)
AGENT_GLOB="config/live/agents/*.md"
PLUGIN_GLOB="plugins/*.js"
BIN_FILES=(
  "lib/session-archive.py:session-archive.py"
  "lib/agent-finished-notify.py:agent-finished-notify.py"
)
HELPER_FILES=(
  "lib/health.py:health.py"
  "lib/log-rung.py:log-rung.py"
  "lib/log-agent-issue.py:log-agent-issue.py"
  "lib/secret-scan.sh:secret-scan.sh"
  "lib/session-budget.py:session-budget.py"
  "scripts/ladder.py:ladder.py"
  "scripts/gen-fallbacks.py:gen-fallbacks.py"
)
SKILLS_DIR="skills"

# ── Preflight ───────────────────────────────────────────────────────────────
command -v python3 >/dev/null 2>&1 || err "python3 is required"
command -v git >/dev/null 2>&1 || err "git is required"
if ! command -v opencode >/dev/null 2>&1; then
  warn "opencode is not on PATH. Install OpenCode V2 before starting a session."
fi
if ! command -v jq >/dev/null 2>&1; then
  warn "jq is not installed. JSON is validated with python3 instead."
fi

for item in "${CONFIG_FILES[@]}" "${BIN_FILES[@]}" "${HELPER_FILES[@]}"; do
  src="${item%%:*}"
  [[ -f "${REPO_ROOT}/${src}" ]] || err "Missing source: ${src}"
done
compgen -G "${REPO_ROOT}/${AGENT_GLOB}" >/dev/null || err "No agent files found"
compgen -G "${REPO_ROOT}/${PLUGIN_GLOB}" >/dev/null || err "No plugin files found"
[[ -d "${REPO_ROOT}/${SKILLS_DIR}" ]] || err "Missing skills directory"

validate_json() {
  python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$1" \
    || err "Invalid JSON: $1"
}
for item in "${CONFIG_FILES[@]}"; do
  src="${item%%:*}"
  case "$src" in *.json) validate_json "${REPO_ROOT}/${src}" ;; esac
done

# ── Helpers ─────────────────────────────────────────────────────────────────
backup_file() {
  local file="$1"
  [[ -f "$file" ]] || return 0
  local backup="${file}.bak.$(date +%Y%m%d-%H%M%S)"
  if [[ "$DRY_RUN" == "true" ]]; then
    log "Would back up: ${file} -> ${backup}"
  else
    cp "$file" "$backup"
    log "Backed up: ${file} -> ${backup}"
  fi
}

install_file() {
  local src="$1" dst="$2"
  if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then
    return 0
  fi
  if [[ "$DRY_RUN" == "true" ]]; then
    if [[ -f "$dst" ]]; then
      log "Would replace: ${dst}"
    else
      log "Would create:  ${dst}"
    fi
    return 0
  fi
  mkdir -p "$(dirname "$dst")"
  backup_file "$dst"
  cp "$src" "$dst"
  log "Installed: ${dst}"
}

make_executable() {
  [[ "$DRY_RUN" == "true" ]] && return 0
  chmod +x "$1"
}

write_wrapper() {
  local dst="$1" body="$2"
  local tmp
  tmp="$(mktemp)"
  printf '#!/usr/bin/env bash\nset -euo pipefail\n%s\n' "$body" > "$tmp"
  if [[ -f "$dst" ]] && cmp -s "$tmp" "$dst"; then
    rm -f "$tmp"; return 0
  fi
  if [[ "$DRY_RUN" == "true" ]]; then
    log "Would write wrapper: ${dst}"
    rm -f "$tmp"; return 0
  fi
  mkdir -p "$(dirname "$dst")"
  backup_file "$dst"
  install -m 0755 "$tmp" "$dst"
  rm -f "$tmp"
}

install_tree() {
  local src="$1" dst="$2" file rel
  while IFS= read -r -d '' file; do
    rel="${file#"$src"/}"
    install_file "$file" "${dst}/${rel}"
  done < <(find "$src" -type f -print0)
}

# ── Plan ────────────────────────────────────────────────────────────────────
log "TBRN-OPENCODE installer"
log "Repo:       ${REPO_ROOT}"
log "Config dir: ${CONFIG_DIR}"
log "Bin dir:    ${BIN_DIR}"
[[ "$DRY_RUN" == "true" ]] && log "DRY RUN: no files will change"
echo

log "Installing config, agents, plugins, helpers, and skills."
log "Run with --dry-run to list every target."
echo

if [[ "$DRY_RUN" == "false" && "$FORCE" == "false" ]]; then
  read -rp "Proceed with installation? [y/N] " confirm
  [[ "$confirm" =~ ^[Yy]$ ]] || { log "Aborted"; exit 0; }
  echo
fi

# ── Install ─────────────────────────────────────────────────────────────────
log "Installing config..."
for item in "${CONFIG_FILES[@]}"; do
  install_file "${REPO_ROOT}/${item%%:*}" "${CONFIG_DIR}/${item##*:}"
done

log "Installing agents..."
shopt -s nullglob
for src in "${REPO_ROOT}"/${AGENT_GLOB}; do
  install_file "$src" "${CONFIG_DIR}/agents/$(basename "$src")"
done

log "Installing plugins..."
for src in "${REPO_ROOT}"/${PLUGIN_GLOB}; do
  install_file "$src" "${CONFIG_DIR}/plugins/$(basename "$src")"
done
shopt -u nullglob

log "Installing helpers..."
for item in "${HELPER_FILES[@]}"; do
  dst="${CONFIG_DIR}/lib/${item##*:}"
  install_file "${REPO_ROOT}/${item%%:*}" "$dst"
  case "${item##*:}" in *.py|*.sh) make_executable "$dst" ;; esac
done

log "Installing plugin scripts..."
for item in "${BIN_FILES[@]}"; do
  dst="${BIN_DIR}/${item##*:}"
  install_file "${REPO_ROOT}/${item%%:*}" "$dst"
  make_executable "$dst"
done

log "Installing skills..."
for skill in "${REPO_ROOT}/${SKILLS_DIR}"/*; do
  [[ -d "$skill" ]] || continue
  install_tree "$skill" "${CONFIG_DIR}/skills/$(basename "$skill")"
done

log "Installing wrappers..."
write_wrapper "${BIN_DIR}/opencode-ladder" \
  "exec env STAGING=\"${CONFIG_DIR}\" python3 \"${CONFIG_DIR}/lib/ladder.py\" \"\$@\""
write_wrapper "${BIN_DIR}/opencode-gen-agents" \
  "exec python3 \"${CONFIG_DIR}/lib/gen-fallbacks.py\" --out \"${CONFIG_DIR}/agents\" --chains \"${CONFIG_DIR}/chains.json\" \"\$@\""

# ── Verify ──────────────────────────────────────────────────────────────────
if [[ "$DRY_RUN" == "false" ]]; then
  log "Verifying..."
  python3 "${CONFIG_DIR}/lib/gen-fallbacks.py" --check \
    --out "${CONFIG_DIR}/agents" --chains "${CONFIG_DIR}/chains.json" \
    || err "Generated agents do not match chains.json"
  MODEL_HEALTH_FILE="$(mktemp)" RUNG_LOG_FILE="$(mktemp)" STAGING="${CONFIG_DIR}" \
    python3 "${CONFIG_DIR}/lib/ladder.py" --dry-run coder >/dev/null \
    || err "Ladder dry-run failed"
  log "Verification passed"
else
  log "Dry run complete"
fi

echo
cat <<EOF
Next steps:

1. Add your provider credentials with OpenCode's auth flow:
     opencode auth login <provider>
   Or define a provider block in ${CONFIG_DIR}/opencode.json.

2. Edit ${CONFIG_DIR}/chains.json so every rung points at a model you can use.
   Then run:
     opencode-gen-agents

3. Start OpenCode and press Tab to select mastermind.

Docs: README.md, SETUP.md, docs/architecture.md, docs/operations.md
EOF
