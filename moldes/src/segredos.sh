#!/bin/sh
# Impede que um segredo entre no repositório. Só exige Git e Docker.
# Uso: segredos.sh [--preparado] [pasta]
#   --preparado confere só o que vai entrar no próximo commit (usado antes de cada commit).
staged=false
[ "${1:-}" = --preparado ] && { staged=true; shift; }
cd "${1:-$(dirname "$0")}" || exit 2
failed=0

fail() {
  failed=1
  echo "$1"
  [ -z "${2:-}" ] || echo "$2" | sed 's/^/  /'
}

# The scanner never prints the secret, and a comment in the code cannot silence it.
scan() {
  docker run --rm --network none --user "$(id -u):$(id -g)" -v "$1:/repo:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 \
    "$2" /repo --redact --no-banner --ignore-gitleaks-allow --verbose $3 2>&1
}

root=$(git rev-parse --show-toplevel 2>/dev/null)
if [ -n "$root" ]; then
  if $staged; then
    names=$(git diff --cached --name-only --diff-filter=d)
    report=$(scan "$root" git "--staged --pre-commit") || fail "Segredo no que vai entrar no commit:" "$report"
  else
    names=$(git ls-files)
    if [ "$(git rev-parse --is-shallow-repository)" = true ]; then
      fail "O histórico está incompleto, e por isso não pode ser conferido. Use fetch-depth: 0."
    fi
    report=$(scan "$root" git) || fail "Segredo no histórico do Git. Ele já vazou: revogue antes de tudo." "$report"
  fi
elif [ -n "${CI:-}" ] || $staged; then
  fail "Esta pasta não é um repositório Git."
fi
if ! $staged; then
  names=${names:-$(find . -name node_modules -prune -o -type f -print)}
  # Only what could enter the repository: files that Git ignores never do.
  files=$(mktemp -d)
  trap 'rm -rf "$files"' EXIT
  if [ -n "$root" ]; then
    git ls-files -coz --exclude-standard | tar --create --null --ignore-failed-read --files-from=- 2>/dev/null |
      tar --extract --directory="$files"
  else
    tar --create --exclude=node_modules . | tar --extract --directory="$files"
  fi
  report=$(scan "$files" dir) || fail "Segredo nos arquivos:" "$report"
fi

found=$(echo "$names" | grep -Ei \
  '(^|/)(\.env[^/]*|\.netrc|\.pgpass|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)|credentials(\.json)?)$|\.(pem|key|p12|pfx|jks|keystore|kdbx)$|(^|/)segredos/')
[ -z "$found" ] || fail "Arquivo que costuma guardar segredo não entra no repositório:" "$found"

if [ -d frontend/src ]; then
  found=$(grep -rnE 'import\.meta\.env\.VITE_[A-Z_]*(KEY|SECRET|TOKEN|PASS|CREDENTIAL)' frontend/src)
  [ -z "$found" ] || fail "O que o frontend usa fica público no navegador. Mova para o backend:" "$found"
fi

# Every secret has a documented use, impact and rotation.
if [ -d backend/src ]; then
  for name in $(grep -rhoE 'read_secret\(\s*"[A-Z0-9_]+"' backend/src | grep -oE '[A-Z][A-Z0-9_]+' | sort -u); do
    grep -qs "^| \`$name\` |" SEGREDOS.md || fail "Segredo sem registro em SEGREDOS.md: $name"
  done
fi

[ "$failed" = 0 ] && echo "Nenhum segredo encontrado."
exit "$failed"
