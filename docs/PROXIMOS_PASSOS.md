# Onde paramos e próximos passos

> Atualizado em 2026-12-29.

## Situação

| Etapa | Situação |
|---|---|
| Plano, A e B | Na `main` |
| C. Linha assistida | Construída e ensaiada sem LLM. Falta a primeira fatia real |

A etapa C só fica pronta quando uma fatia for do pedido ao PR com o agente de verdade.

## O que a Patricia precisa fazer

1. [ ] Revisar o PR da etapa C. As escolhas estão em `docs/decisoes/0009` e `0010`.
2. [ ] Criar a chave do modelo, exclusiva e com limite de gasto (`ambiente/README.md`).
3. [ ] Escolher o primeiro pedido pequeno e o teto de gasto. A skill `especificador` ajuda.
4. [ ] Criar os repositórios privados do serviço e dos cenários (`linha/README.md`).
5. [ ] Commitar as edições de `docs/PLANO_FABRICA.md`. Elas só existem nesta máquina.

## O que ainda falta no molde

- Exclusão de conta a pedido da pessoa (LGPD). Hoje só é possível desativar.
- Teste no navegador dentro do CI. Foi executado à mão na etapa B.
- Segundo fator de autenticação.

## Para retomar

> Leia `docs/PROXIMOS_PASSOS.md` e rode a primeira fatia real da etapa C.
