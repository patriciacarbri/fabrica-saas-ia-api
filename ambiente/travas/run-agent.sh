#!/bin/sh
# Arguments: agent name and budget in dollars. Reads /input/prompt.md and /input/schema.json.
set -eu
agent=$1 budget=$2

# Future versions may skip hooks by default in print mode. Prove they run, at no cost,
# against a local imitation of the API, before giving the agent any work.
marker=$(mktemp -u)
python /opt/fabrica/fake_api.py /tmp/fake-port >/dev/null 2>&1 &
fake=$!
while [ ! -s /tmp/fake-port ]; do sleep 0.1; done
FACTORY_PREFLIGHT=$marker ANTHROPIC_BASE_URL="http://127.0.0.1:$(cat /tmp/fake-port)" \
  ANTHROPIC_API_KEY=fake CLAUDE_CODE_OAUTH_TOKEN='' \
  timeout 60 claude -p ok --dangerously-skip-permissions --no-session-persistence >/tmp/preflight.log 2>&1 || true
kill $fake
if [ ! -e "$marker" ]; then
  echo "As travas do agente não estão ativas. Nada foi executado." >&2
  cat /tmp/preflight.log >&2
  exit 70
fi

set -- --agent "$agent" --max-budget-usd "$budget"
[ -s /input/schema.json ] && set -- "$@" --json-schema "$(cat /input/schema.json)"
exec claude -p "$@" --plugin-dir /opt/data-squad --strict-mcp-config --output-format json \
  --no-session-persistence --dangerously-skip-permissions </input/prompt.md
