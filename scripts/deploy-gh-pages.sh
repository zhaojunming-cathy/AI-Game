#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "▶ [1/4] Running WSOP / TDA poker engine unit tests..."
npm test

echo "▶ [2/4] Building production bundle for GitHub Pages (with clean empty VITE_DEEPSEEK_API_KEY)..."
VITE_DEEPSEEK_API_KEY="" npm run build
touch dist/.nojekyll

echo "▶ [3/4] Verifying zero secret API keys in dist/..."
if grep -R -E 'sk-[A-Za-z0-9]{20,}' dist/ >/dev/null 2>&1; then
  echo "❌ Error: Secret API key pattern (sk-*) detected in dist/! Aborting deploy." >&2
  exit 1
fi

echo "▶ [4/4] Committing dist/ to gh-pages branch and pushing to origin..."
TMP_INDEX="$ROOT_DIR/.git/gh-pages-deploy.index"
rm -f "$TMP_INDEX"
trap 'rm -f "$TMP_INDEX"' EXIT

GIT_WORK_TREE="$ROOT_DIR/dist" GIT_INDEX_FILE="$TMP_INDEX" git add -A
TREE_SHA="$(GIT_INDEX_FILE="$TMP_INDEX" git write-tree)"
MAIN_SHA="$(git rev-parse --short HEAD)"
COMMIT_MSG="deploy(gh-pages): publish dist from ${MAIN_SHA}"

if git show-ref --verify --quiet refs/heads/gh-pages; then
  PARENT_SHA="$(git rev-parse refs/heads/gh-pages)"
  PARENT_TREE="$(git rev-parse "${PARENT_SHA}^{tree}")"
  if [[ "$TREE_SHA" == "$PARENT_TREE" ]]; then
    echo "ℹ️  dist/ tree matches current local gh-pages (${PARENT_SHA:0:7}); pushing ref to ensure remote is synced..."
    COMMIT_SHA="$PARENT_SHA"
  else
    COMMIT_SHA="$(git commit-tree "$TREE_SHA" -p "$PARENT_SHA" -m "$COMMIT_MSG")"
    git update-ref refs/heads/gh-pages "$COMMIT_SHA"
  fi
else
  COMMIT_SHA="$(git commit-tree "$TREE_SHA" -m "$COMMIT_MSG")"
  git update-ref refs/heads/gh-pages "$COMMIT_SHA"
fi

AGY_GH_SCRIPT="$HOME/.gemini/config/plugins/github/skills/github/scripts/gh"
if [[ -n "${GH_CRED_HELPER:-}" ]]; then
  git -c credential.https://github.com.helper= \
      -c "credential.https://github.com.helper=${GH_CRED_HELPER}" \
      push origin +gh-pages:gh-pages
elif [[ -x "$AGY_GH_SCRIPT" ]]; then
  git -c credential.https://github.com.helper= \
      -c "credential.https://github.com.helper=!${AGY_GH_SCRIPT} auth git-credential" \
      push origin +gh-pages:gh-pages
else
  git push origin +gh-pages:gh-pages
fi

echo "✅ Successfully deployed ${COMMIT_SHA:0:7} to https://zhaojunming-cathy.github.io/AI-Game/"
