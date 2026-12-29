#!/bin/sh
# Exit code 2 sends the agent back to work, with the output below as the reason.
# Claude Code gives up after 8 blocks in a row: the gatekeeper repeats these checks outside.
if [ "${FACTORY_PREFLIGHT:-}" ]; then
  touch "$FACTORY_PREFLIGHT"
  exit 0
fi
case "$FACTORY_ROLE" in
  build) output=$(sh /opt/fabrica/check.sh 2>&1) ;;
  tests) output=$(cd /work/backend && ruff check . 2>&1 && ruff format --check . 2>&1 && pytest --collect-only 2>&1) ;;
  *) exit 0 ;;
esac || {
  echo "$output" | tail -150 >&2
  exit 2
}
