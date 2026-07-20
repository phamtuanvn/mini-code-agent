#!/usr/bin/env bash
# Publish mini-code-agent to GitHub (run from repo root)
#
# Option A — token in env (Cursor/cloud thường inject sẵn):
#   bash publish.sh
#
# Option B — token inline:
#   GH_TOKEN=ghp_xxxx bash publish.sh
set -euo pipefail

cd "$(dirname "$0")"

if ! gh auth status &>/dev/null; then
  if [ -z "${GH_TOKEN:-}" ]; then
    echo "Not authenticated. Set GH_TOKEN or run: gh auth login"
    echo "Create token: https://github.com/settings/tokens/new (scope: repo)"
    exit 1
  fi
  # Only login if not already authenticated AND token provided inline
  echo "$GH_TOKEN" | gh auth login --with-token
fi

# If GH_TOKEN is set, gh uses it automatically — no need to call auth login again.

REPO_NAME="${REPO_NAME:-mini-code-agent}"

if gh repo view "$REPO_NAME" &>/dev/null; then
  echo "Repo $REPO_NAME already exists, pushing..."
  git remote remove origin 2>/dev/null || true
  git remote add origin "https://github.com/$(gh api user -q .login)/${REPO_NAME}.git"
  git push -u origin HEAD:main
else
  gh repo create "$REPO_NAME" \
    --public \
    --description "Local coding agent for small Python projects via Ollama" \
    --source=. \
    --remote=origin \
    --push
fi

echo ""
echo "Done: https://github.com/$(gh api user -q .login)/${REPO_NAME}"
