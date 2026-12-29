# 0012. Guardar segredos e impedir vazamentos

- **Situação:** proposta, aguarda a revisão da Patricia no PR
- **Data:** 2026-12-29
- **Decidido por:** Patricia pediu a regra. O desenho é do Claude

## Contexto

O repositório é público e agentes escrevem código. A busca de segredos só cobria a pasta do
molde, não via o histórico e podia ser silenciada por um comentário. Os segredos chegavam por
variável de ambiente.

## Decisão

- **Guardar:** um arquivo por segredo, fora de repositórios e só para o dono.
  `linha/secret_store.py` grava sem mostrar o valor.
- **Entregar:** em `/run/secrets`, somente leitura e só ao container que precisa. O serviço não
  inicia fora do ambiente local se um segredo vier por variável.
- **Não deixar entrar:** `segredos.sh` antes do commit e no CI, em todo o histórico. Comentário
  não silencia. O porteiro recusa arquivos que costumam guardar segredos.
- **Não deixar sair:** o log mascara os valores. A linha recusa o trabalho em que a ferramenta
  gravou o próprio segredo.
- **Registrar:** `SEGREDOS.md` diz para que serve, o que acontece se vazar e como trocar. Um
  segredo usado no código e sem registro reprova o CI.
- **Vazou:** revogar, trocar, investigar, limpar e registrar, nesta ordem.

## Evidência

Consultado em 2026-12-29:

- CONFIRMADO: a OWASP recomenda evitar variáveis de ambiente, conferir antes do commit, nunca
  registrar segredos em log e, no vazamento, revogar imediatamente. Fonte:
  https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- CONFIRMADO: segredos do Compose ficam em `/run/secrets`, por serviço. Fonte:
  https://docs.docker.com/compose/how-tos/use-secrets/
- CONFIRMADO: o Django aceita ler `SECRET_KEY` de arquivo e trocá-la com
  `SECRET_KEY_FALLBACKS`. Fonte: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- CONFIRMADO: variáveis `VITE_*` vão para o código do navegador. Fonte:
  https://vite.dev/guide/env-and-mode
- CONFIRMADO: depois de revogado o segredo, em geral não é preciso reescrever o histórico.
  Fonte: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository
- CONFIRMADO: o OWASP ASVS 5.0 pede, no nível 2, uma solução de gestão de segredos, como um
  cofre (13.3.1), e menor privilégio (13.3.2). Fonte: https://github.com/OWASP/ASVS/tree/v5.0.0

## Consequências

- **Lacuna:** arquivos com permissão restrita não são um cofre. O item 13.3.1 fica para a etapa
  F, quando houver servidor.
- A conferência antes do commit precisa ser ligada em cada cópia e pode ser pulada. O CI não.
- A busca reconhece formatos conhecidos. Uma senha comum ou um valor disfarçado pode passar.
- O log mascara só os segredos lidos por `read_secret`, e só o que passa pelo log do Django.
