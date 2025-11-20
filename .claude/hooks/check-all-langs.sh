#!/usr/bin/env bash
set -euxo pipefail

# Collect files Claude touched
if [ -n "${CLAUDE_FILE_PATHS:-}" ]; then
  FILES="$CLAUDE_FILE_PATHS"
else
  FILES="$@"
fi

# Run checks per file type
for file in $FILES; do
  case "$file" in
    # ---------------- Python ----------------
    *.py)
      echo "[hooks] Python: $file"
      black --quiet "$file"
      ruff check --fix "$file" || true
      pylint "$file" || true
      mypy --ignore-missing-imports "$file" || true
      ;;

    # ---------------- JavaScript / TypeScript ----------------
    *.js|*.jsx|*.ts|*.tsx)
      echo "[hooks] JS/TS: $file"
      prettier --write "$file"
      eslint --fix "$file" || true
      ;;

    # ---------------- Go ----------------
    *.go)
      echo "[hooks] Go: $file"
      go fmt "$file"
      golangci-lint run "$file" || true
      ;;

    # ---------------- Rust ----------------
    *.rs)
      echo "[hooks] Rust: $file"
      rustfmt "$file"
      cargo clippy --quiet -- "$file" || true
      ;;

    # ---------------- Java ----------------
    *.java)
      echo "[hooks] Java: $file"
      google-java-format -i "$file" || true
      # Uncomment if you have Checkstyle configured:
      # checkstyle -c /google_checks.xml "$file" || true
      ;;

    # ---------------- C / C++ ----------------
    *.c|*.h|*.cpp|*.hpp)
      echo "[hooks] C/C++: $file"
      clang-format -i "$file" || true
      clang-tidy "$file" --quiet || true
      ;;

    # ---------------- Dart / Flutter ----------------
    *.dart)
      echo "[hooks] Dart/Flutter: $file"
      dart format "$file"
      dart analyze "$file" || true
      # Uncomment to also run tests on every edit:
      # flutter test || true
      ;;

    # ---------------- Web / Config ----------------
    *.html|*.css|*.scss|*.json|*.yaml|*.yml|*.md)
      echo "[hooks] Web/markup: $file"
      prettier --write "$file" || true
      ;;

    # ---------------- Default ----------------
    *)
      echo "[hooks] No checks configured for $file"
      ;;
  esac
done

# ---------------- Git Checkpoint ----------------
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "[hooks] Creating Git checkpoint..."

  if [ -n "${FILES:-}" ]; then
    git add $FILES
  fi

  # Prepare file list and diffstat for commit message
  FILE_SUMMARY=$(echo "$FILES" | tr ' ' '\n' | sed 's/^/ - /')
  DIFF_STAT=$(git diff --cached --stat)

  git commit -m "[claude-checkpoint] $(date -u +"%Y-%m-%dT%H:%M:%SZ")\n\nChanged files:\n$FILE_SUMMARY\n\n$DIFF_STAT" || true

  # Optional: tag checkpoints for easy lookup
  # git tag "claude-$(date +%s)"
else
  echo "[hooks] Not a git repo, skipping checkpoint."
fi
