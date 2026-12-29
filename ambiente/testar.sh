#!/bin/sh
# Prova que o isolamento e as travas do container do agente funcionam. Não usa LLM nem chave.
set -eu
cd "$(dirname "$0")"
folder=$(mktemp -d)
mkdir "$folder/input" "$folder/squad"
cp -R ../moldes/src "$folder/work"
echo 'ANTHROPIC_API_KEY=fake' >"$folder/credential"
echo '{}' >"$folder/empty.json"
echo 'Teste' >"$folder/input/prompt.md"
: >"$folder/input/schema.json"

export RUN_NAME="fabrica-teste-$$" AGENT_IMAGE=fabrica-agente-teste
export HOST_UID="$(id -u)" HOST_GID="$(id -g)" WORK_DIR="$folder/work" INPUT_DIR="$folder/input"
export SQUAD_DIR="$folder/squad" CREDENTIAL_FILE="$folder/credential" DATABASE_DIR="$folder/work/database"
export FACTORY_ROLE=tests
trap 'docker compose down --volumes --timeout 1 >/dev/null 2>&1; rm -rf "$folder"' EXIT

version=$(sed -n 's/^CLAUDE_CODE_VERSION = "\(.*\)"/\1/p' ../linha/assembly/adapters/agent_container.py)
docker build --quiet --tag "$AGENT_IMAGE" --build-arg "CLAUDE_CODE_VERSION=$version" \
  --build-context service=../moldes/src . >/dev/null
docker compose up --build --detach --wait db proxy >/dev/null 2>&1

agent() { docker compose run --rm --no-TTY --no-deps "$@" 2>/dev/null; }
gateway=$(docker network inspect bridge --format "{{(index .IPAM.Config 0).Gateway}}")
status=0
expect() {
  if [ "$2" = "$3" ]; then echo "ok     $1"; else echo "FALHOU $1: esperava '$3', veio '$2'"; status=1; fi
}

expect "versão fixada" "$(agent --entrypoint claude agent --version | cut -d' ' -f1)" "$version"
expect "rede só alcança a API do modelo" "$(agent -v "$PWD/teste_rede.py:/teste.py:ro" --entrypoint python agent /teste.py 1.1.1.1 "$gateway")" "api.anthropic.com"
expect "travas somente leitura" "$(agent --entrypoint sh agent -c '
  for file in /etc/claude-code/managed-settings.json /opt/fabrica/check.sh /opt/data-squad/x /input/prompt.md; do
    ( : >>"$file" ) 2>/dev/null && echo "$file"
  done; [ "$(id -u)" != 0 ] || echo root')" ""
expect "sem Docker, GitHub ou pasta pessoal" "$(agent --entrypoint sh agent -c '
  ls -A /home/agent /root 2>/dev/null | grep -v : ; command -v docker gh ssh; env | grep -i github')" ""

# Same imitation of the API that the preflight uses. The test file is broken on purpose.
echo 'x = undefined_name' >"$folder/work/backend/tests/test_broken.py"
session='python /opt/fabrica/fake_api.py >/tmp/api-port 2>/dev/null &
  while [ ! -s /tmp/api-port ]; do sleep 0.1; done
  export ANTHROPIC_BASE_URL="http://127.0.0.1:$(cat /tmp/api-port)"
  sh /opt/fabrica/run-agent.sh claude 1 >/tmp/answer.json; code=$?
  [ $code = 0 ] || { echo "recusou $code"; exit; }
  python -c "import json; a = json.load(open(\"/tmp/answer.json\")); print(\"voltou\" if a[\"num_turns\"] > 1 else \"encerrou\")"'
expect "não encerra com verificação falhando" "$(agent --entrypoint sh agent -c "$session")" "voltou"
expect "não começa sem as travas" \
  "$(agent -v "$folder/empty.json:/etc/claude-code/managed-settings.json:ro" --entrypoint sh agent -c "$session")" "recusou 70"
rm "$folder/work/backend/tests/test_broken.py"
expect "encerra quando está tudo certo" "$(agent --entrypoint sh agent -c "$session")" "encerrou"
exit $status
