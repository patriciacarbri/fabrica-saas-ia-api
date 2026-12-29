# 0011. A fábrica é agnóstica

- **Situação:** aceita. Substitui, em 0004, o uso do `data-squad`
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

A primeira versão da etapa C só funcionava com um plugin, um agente e uma chave de API
específicos. Trocar qualquer um deles exigia mudar a linha.

## Decisão

- A fábrica é o padrão, e qualquer plugin, IA ou pessoa se enquadra nele.
- Ela não chama IA, não pede chave e não escolhe modelo. Entrega uma tarefa em formato único
  e confere o resultado.
- Nenhuma ferramenta ou fornecedor é citado em `linha/`, `oficina/`, `moldes/`, `pedidos/` ou
  `painel/`. O que é de uma ferramenta fica na pasta dela, fora deste repositório.
- As regras são as mesmas para todas. Não há exceção por ferramenta.

## Evidência

Decisão da Patricia. Não depende de fonte externa. `linha/tests/test_agnostic.py` reprova o
CI se um nome conhecido voltar.

## Consequências

- Trocar de ferramenta não muda a linha.
- Cada ferramenta precisa de uma pasta com três arquivos (`oficina/README.md`).
- O teste só reconhece os nomes da lista dele. Ferramenta nova entra na lista.
- A linha não mede nem limita o gasto da ferramenta.
- `CLAUDE.md` e `.claude/` continuam aqui para quem desenvolve a fábrica. A linha não os usa.
