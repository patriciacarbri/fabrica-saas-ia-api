#!/bin/sh
# Todas as verificações do serviço, iguais aqui e no CI. Só exige Docker.
# Usa um projeto Compose próprio: não toca nos dados do ambiente local.
set -u
cd "$(dirname "$0")"

export PROJECT_NAME="${CHECK_PROJECT_NAME:-saas-verificacao}"
export WEB_PORT="${CHECK_WEB_PORT:-15173}" MAIL_PORT="${CHECK_MAIL_PORT:-18025}"
export HOST_UID="${HOST_UID:-$(id -u)}" HOST_GID="${HOST_GID:-$(id -g)}"
logs=$(mktemp -d)
trap 'docker compose --profile checks down --volumes --remove-orphans >/dev/null 2>&1; rm -rf "$logs"' EXIT

backend() { docker compose run --rm -T --no-deps backend-checks "$@"; }
frontend() { docker compose run --rm -T --no-deps frontend "$@"; }

# Runs a check in the background and keeps its output and result.
check() {
  name=$1
  shift
  { "$@" >"$logs/$name.log" 2>&1; echo $? >"$logs/$name.status"; } &
}

contract_is_current() {
  backend python manage.py export_openapi_schema --api config.api.api --indent 2 \
    2>/dev/null >"$logs/openapi.json" && diff -u contract/openapi.json "$logs/openapi.json"
}

client_is_current() {
  frontend npx openapi-typescript /contract/openapi.json 2>/dev/null >"$logs/schema.d.ts" &&
    diff -u frontend/src/services/api-schema.d.ts "$logs/schema.d.ts"
}

no_vulnerable_dependencies() {
  docker run --rm -v "$PWD:/repo:ro" ghcr.io/google/osv-scanner:v2.8.1 scan source \
    --lockfile /repo/backend/uv.lock --lockfile /repo/frontend/package-lock.json \
    --lockfile /repo/browser/package-lock.json
}

# Compares with the version already delivered. BASE_REF is the branch the change goes to.
contract_is_compatible() {
  base="${BASE_REF:-origin/main}"
  if ! git rev-parse --verify --quiet "$base" >/dev/null; then
    [ -z "${CI:-}" ] || return 1
    echo "Sem $base para comparar."
    return 0
  fi
  git show "$base:./contract/openapi.json" >"$logs/base.json" 2>/dev/null || return 0
  cp contract/openapi.json "$logs/current.json"
  chmod -R a+rX "$logs"
  docker run --rm --network none -v "$logs:/specs:ro" tufin/oasdiff:v1.46.0 \
    breaking /specs/base.json /specs/current.json --fail-on ERR
}

starts_with_one_command() {
  docker compose up --wait --wait-timeout 120 &&
    curl --fail --silent --show-error "http://localhost:$WEB_PORT/api/v1/health"
}

# Changes the permission rules one by one. A change that no test notices is a missing test.
tests_notice_changes() {
  backend sh -c 'cp -r /app /tmp/mutation && cd /tmp/mutation && mutmut run &&
    left=$(mutmut results) && echo "$left" && [ -z "$left" ]'
}

echo "Preparando imagens e banco..."
if ! { docker compose --profile checks build && docker compose --profile checks pull --quiet --ignore-buildable && docker compose up --wait db; } >"$logs/setup.log" 2>&1; then
  tail -60 "$logs/setup.log"
  exit 1
fi

check backend-estilo-e-seguranca backend sh -c "ruff check . && ruff format --check ."
check backend-tipos backend mypy
check backend-migrations backend python manage.py makemigrations --check --dry-run
check backend-testes backend pytest
check backend-codigo-morto backend vulture
check backend-mutacao tests_notice_changes
check contrato-atualizado contract_is_current
check cliente-atualizado client_is_current
check contrato-compativel contract_is_compatible
check segredos ./segredos.sh
check avisos-do-sonar ./avisos-sonar.sh
check dependencias no_vulnerable_dependencies
check frontend-tipos frontend npm run --silent types
check frontend-estilo frontend npm run --silent lint
check frontend-codigo-morto frontend npm run --silent unused
check frontend-testes frontend npm run --silent test
check frontend-build frontend npx vite build --outDir /tmp/dist --emptyOutDir
check sobe-com-um-comando starts_with_one_command
wait
# After the others, because a busy machine makes a browser miss its time limits.
check navegador docker compose run --rm -T --no-deps browser
wait

failed=0
for status in "$logs"/*.status; do
  name=$(basename "$status" .status)
  if [ "$(cat "$status")" = 0 ]; then
    echo "ok     $name"
  else
    failed=1
    echo "FALHOU $name"
    tail -80 "$logs/$name.log" | sed 's/^/       /'
  fi
done
exit $failed
