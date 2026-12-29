#!/bin/sh
# Acusa antes do PR os avisos que o SonarQube Cloud já apontou neste projeto.
# Não substitui a análise dele: cobre só as regras abaixo. Apareceu um aviso novo? Inclua aqui.
# Uso: avisos-sonar.sh [pasta]
cd "${1:-$(dirname "$0")}" || exit 2
failed=0

# Arguments: explanation, pattern, what makes a line acceptable and the files to search.
forbid() {
  reason=$1 pattern=$2 acceptable=$3
  shift 3
  found=$(grep -rnEi --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=tests "$@" -e "$pattern" . | grep -vE -e "$acceptable")
  if [ -n "$found" ]; then
    failed=1
    echo "$reason"
    echo "$found" | sed 's/^/  /'
  fi
}

forbid "Senha escrita no código. Leia do ambiente ou gere na hora:" \
  "^[[:space:]]*[\"']?[a-z_]*(password|passwd|pwd|passphrase)[a-z_]*[\"']?[[:space:]]*[:=][[:space:]]*f?[\"'][^\"']" \
  '^$' --include='*.py'
forbid "Permissão de escrita para qualquer usuário. Dê a pasta a um usuário com chown:" \
  "chmod[[:space:]]+(-[a-z]+[[:space:]]+)*([ugo]*[oa][ugoa]*[+=][rxst]*w|\+[rxst]*w|[0-7]{2,3}[2367]([[:space:]]|$))" \
  '^$' --include='*Dockerfile*'
forbid "Dependência Python sem versão travada. Use pip install --require-hashes -r:" \
  "pip3? install.*[[:space:]](-r|--requirement)[[:space:]=]" \
  '--require-hashes' --include='*Dockerfile*' --include='*.yml' --include='*.yaml' --include='*.sh'
forbid "Endereço IP fixo no código. Receba por argumento ou configuração:" \
  "[\"'][0-9]{1,3}(\.[0-9]{1,3}){3}[\"':/]" \
  '127\.0\.0\.1|0\.0\.0\.0' --include='*.py'
forbid "Pasta temporária pública, que qualquer usuário lê e altera. Use uma pasta própria:" \
  "[\"'\`]/tmp/" '^$' --include='*.py' --include='*.ts' --include='*.tsx' --include='*.js'
forbid "Caminho de arquivo vindo direto da linha de comando. Escolha entre valores conhecidos:" \
  "(open|Path)\(sys\.argv" '^$' --include='*.py'

root=$(find . \( -name node_modules -o -name .git \) -prune -o -name '*Dockerfile*' -type f \
  -exec grep -lE '^FROM ' {} + | xargs -r grep -LE '^USER ')
if [ -n "$root" ]; then
  failed=1
  echo "Imagem que roda como root. Termine o Dockerfile com USER:"
  echo "$root" | sed 's/^/  /'
fi
exit $failed
