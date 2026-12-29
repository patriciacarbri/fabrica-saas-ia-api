# 0009. Container do agente

- **Situação:** proposta, aguarda a revisão da Patricia no PR da etapa C
- **Data:** 2026-12-29
- **Decidido por:** Claude, a partir das seções de ambiente e travas do plano

## Contexto

O agente trabalha sem acompanhamento. O container precisa limitar o que ele alcança mesmo
que ele erre ou siga uma instrução maliciosa.

## Decisão

- Claude Code 2.1.358, sem atualização automática, com `--dangerously-skip-permissions`:
  quem limita é o container, não a pergunta de permissão.
- Rede interna do Docker sem saída. A única ponte é um proxy (tinyproxy) que só aceita
  `api.anthropic.com`. O firewall do container de referência da Anthropic exigiria
  `NET_ADMIN` dentro do container do agente. O proxy dispensa essa permissão.
- Hooks em `managed-settings.json`, do root, com `allowManagedHooksOnly`.
- Antes de cada execução, uma imitação local da API confirma que o Stop hook roda.
- A chave fica em `~/.config/fabrica/agente.env`, exclusiva e com limite no Console.
- Dependências vêm instaladas na imagem. O agente não instala nada.

## Evidência

- CONFIRMADO: em container, `--dangerously-skip-permissions` não impede vazamento do que
  estiver acessível nele. Fonte: https://code.claude.com/docs/en/devcontainer, 2026-12-29.
- CONFIRMADO: `disableAllHooks` do projeto não desliga hooks gerenciados, e o Stop hook
  cede após 8 bloqueios seguidos. Por isso o porteiro repete tudo por fora.
  Fonte: https://code.claude.com/docs/en/hooks, 2026-12-29.
- CONFIRMADO: `--bare` não executa hooks e deve virar o padrão de `-p`. A prova antes de
  cada execução existe para isso. Fonte: https://code.claude.com/docs/en/headless, 2026-12-29.
- CONFIRMADO: `--max-budget-usd` é estimativa e pode ser ultrapassado.
  Fonte: https://code.claude.com/docs/en/cli-reference, 2026-12-29.
- CONFIRMADO por execução: `ambiente/testar.sh`.

## Consequências

- Dependência nova é decisão da Patricia, feita fora da linha.
- O agente não consulta documentação na internet.
- O agente pode ler a própria chave. O limite no Console contém o prejuízo.
