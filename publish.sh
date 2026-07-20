#!/usr/bin/env bash
# Publish mini-code-agent to GitHub
#
#   GH_TOKEN=ghp_xxxx bash publish.sh
#
# GH_TOKEN must be exported or passed inline — gh uses it automatically.
# Do NOT run "gh auth login" if GH_TOKEN is already set.
set -euo pipefail

cd "$(dirname "$0")"

if [ -z "${GH_TOKEN:-}" ] && ! gh auth status &>/dev/null 2>&1; then
  echo "Not authenticated."
  echo ""
  echo "Run with token:"
  echo "  GH_TOKEN=ghp_xxxx bash publish.sh"
  echo ""
  echo "Create token: https://github.com/settings/tokens/new"
  echo "  Classic token, scope: repo"
  exit 1
fi

REPO_NAME="${REPO_NAME:-mini-code-agent}"
USER=$(GH_TOKEN="${GH_TOKEN:-}" gh api user -q .login 2>/dev/null || gh api user -q .login)

echo "Publishing as: $USER"
echo "Repo: $REPO_NAME"

if gh repo view "$USER/$REPO_NAME" &>/dev/null 2>&1; then
  echo "Repo exists — pushing..."
  git remote remove origin 2>/dev/null || true
  git remote add origin "https://github.com/${USER}/${REPO_NAME}.git"
  git branch -M main 2>/dev/null || git checkout -B main
  git push -u origin main
else
  gh repo create "$REPO_NAME" \
    --public \
    --description "Local coding agent for small Python projects via Ollama" \
    --source=. \
    --remote=origin \
    --push
fi

echo ""
echo "Done: https://github.com/${USER}/${REPO_NAME}"
