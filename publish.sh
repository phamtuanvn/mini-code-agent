#!/usr/bin/env bash
# Publish mini-code-agent to GitHub (run from repo root)
# Usage: GH_TOKEN=ghp_xxxx bash publish.sh
set -euo pipefail

if [ -z "${GH_TOKEN:-}" ]; then
  echo "Missing GH_TOKEN."
  echo ""
  echo "1. Create token: https://github.com/settings/tokens/new"
  echo "   Scope: repo (full control)"
  echo ""
  echo "2. Run:"
  echo "   GH_TOKEN=ghp_xxx bash publish.sh"
  exit 1
fi

echo "$GH_TOKEN" | gh auth login --with-token

gh repo create mini-code-agent \
  --public \
  --description "Local coding agent for small Python projects via Ollama" \
  --source=. \
  --remote=origin \
  --push

echo ""
echo "Done: https://github.com/$(gh api user -q .login)/mini-code-agent"
