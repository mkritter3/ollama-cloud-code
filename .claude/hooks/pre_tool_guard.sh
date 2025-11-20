#!/usr/bin/env bash
set -eu

# Read JSON input from Claude via stdin
input=$(cat)

# Example: block any use of `rm -rf *`
if echo "$input" | grep -q -E '"command":.*rm -rf'; then
  echo "Blocked attempt to use rm -rf" >&2
  exit 2
fi

# You can add more guards here as needed

exit 0
