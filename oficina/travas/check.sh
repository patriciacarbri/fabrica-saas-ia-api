#!/bin/sh
# Same checks as the service's verificar.sh that make sense without Docker, side by side.
logs=$(mktemp -d)
check() {
  folder=$1 name=$2
  shift 2
  { cd "/work/$folder" && "$@" >"$logs/$name.log" 2>&1 || mv "$logs/$name.log" "$logs/$name.failed"; } &
}
contract_is_current() {
  python manage.py export_openapi_schema --api config.api.api --indent 2 | diff -u ../contract/openapi.json -
}
client_is_current() {
  openapi-typescript /contract/openapi.json 2>/dev/null | diff -u src/services/api-schema.d.ts -
}
check backend estilo ruff check .
check backend formato ruff format --check .
check backend tipos mypy
check backend migrations python manage.py makemigrations --check --dry-run
check backend testes pytest
check backend codigo-morto vulture
check backend contrato contract_is_current
check . avisos-do-sonar sh avisos-sonar.sh
check frontend cliente client_is_current
check frontend frontend-tipos tsc --noEmit
check frontend frontend-codigo-morto knip
check frontend frontend-estilo eslint . --max-warnings 0
# The dependencies are read-only, and only this loader does not write next to them.
check frontend frontend-testes vitest run --configLoader runner
check frontend frontend-build vite build --configLoader runner --outDir /tmp/dist --emptyOutDir
wait

status=0
for log in "$logs"/*.failed; do
  [ -e "$log" ] || continue
  status=1
  echo "FALHOU $(basename "$log" .failed)"
  tail -60 "$log"
done
rm -rf "$logs"
exit $status
