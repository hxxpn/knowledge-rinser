#!/usr/bin/env bash
# Install Knowledge Rinser globally for OpenCode V2 (macOS / Linux)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DST="${HOME}/.config/opencode/skills/knowledge-rinser"
AGENT_DST="${HOME}/.config/opencode/agents"
CONFIG_PATH="${HOME}/.config/opencode/opencode.jsonc"
DB_PATH="${REPO_DIR}/data/knowledge_rinser.db"

echo "1/3 Installing global skill (${SKILL_DST}) & Sol + Neon subagents (${AGENT_DST}) ..."
mkdir -p "${SKILL_DST}" "${AGENT_DST}"
cp -R "${REPO_DIR}/skill/." "${SKILL_DST}/"
cp "${REPO_DIR}/.opencode/agents/"*.md "${AGENT_DST}/"

echo "2/3 Running pytest via uv ..."
(cd "${REPO_DIR}" && uv run --project . pytest -q)

echo "3/3 Add this under mcp.servers in ${CONFIG_PATH}:"
cat <<EOF

  "knowledge-rinser": {
    "type": "local",
    "protocol": "legacy",
    "command": [
      "uv",
      "run",
      "--project",
      "${REPO_DIR}",
      "python",
      "-m",
      "knowledge_rinser.mcp_server",
      "--seed-paging"
    ],
    "cwd": "${REPO_DIR}",
    "environment": {
      "KNOWLEDGE_RINSER_DB": "${DB_PATH}",
      "PYTHONUNBUFFERED": "1"
    }
  }

Then run: opencode mcp list
EOF
