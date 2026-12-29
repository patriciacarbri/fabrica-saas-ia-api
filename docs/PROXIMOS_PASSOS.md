# Onde paramos e próximos passos

> Atualizado em 2026-12-29.

## Situação

| Etapa | Situação |
|---|---|
| Plano, A e B | Na `main` |
| C. Linha assistida | [PR #8](https://github.com/patriciacarbri/fabrica-saas-ia-api/pull/8) aberto. Refeita para ser agnóstica e mais restrita. Falta a primeira fatia real |

A etapa C só fica pronta quando uma fatia for do pedido ao PR com uma ferramenta de verdade.

## O que a Patricia precisa fazer

1. [ ] Revisar o PR #8 e fazer o merge. As decisões `0009`, `0010` e `0011` já estão aceitas.
2. [ ] Escolher a ferramenta da primeira fatia e montar a pasta dela (`oficina/README.md`).
3. [ ] Escolher o primeiro pedido pequeno (`pedidos/ESPECIFICAR.md`).
4. [ ] Criar os repositórios privados do serviço e dos cenários (`linha/README.md`).
5. [ ] Commitar as edições de `docs/PLANO_FABRICA.md`. Elas só existem nesta máquina.

## O que ainda falta no molde

- Exclusão de conta a pedido da pessoa (LGPD). Hoje só é possível desativar.
- Teste no navegador dentro do CI. Foi executado à mão na etapa B.
- Segundo fator de autenticação.

## Para retomar

Com os itens 1 a 4 resolvidos, a próxima sessão roda a primeira fatia real. Para preencher o
pedido em conjunto, basta pedir antes. Frase para abrir a sessão:

> Leia `docs/PROXIMOS_PASSOS.md` e rode a primeira fatia real da etapa C.
