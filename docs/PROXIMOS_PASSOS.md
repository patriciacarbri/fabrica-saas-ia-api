# Onde paramos e próximos passos

> Atualizado em 2026-12-29.

## Situação

| Etapa | Situação |
|---|---|
| Plano, A e B | Na `main` |
| C. Linha assistida | Na `main`. Falta a primeira fatia real para a etapa ficar pronta |

A etapa C só fica pronta quando uma fatia for do pedido ao PR com uma ferramenta de verdade.

## O que a Patricia precisa fazer

1. [x] PR #8 revisado e com merge em 2026-12-29.
2. [ ] Escolher a ferramenta da primeira fatia e montar a pasta dela (`oficina/README.md`).
3. [ ] Escolher o primeiro pedido pequeno (`pedidos/ESPECIFICAR.md`).
4. [ ] Criar os repositórios privados do serviço e dos cenários (`linha/README.md`).

## O que ainda falta no molde

- Exclusão de conta a pedido da pessoa (LGPD). Hoje só é possível desativar.
- Teste no navegador dentro do CI. Foi executado à mão na etapa B.
- Segundo fator de autenticação.

## Lacunas dos princípios de engenharia

Ordem sugerida. As regras e a situação de cada uma estão no `README.md`.

1. Limites de importação entre `domain`, `application` e `adapters`, na linha e no molde.
2. Tipos e lint da linha no CI, e andamento da fatia com tipos no lugar do dicionário livre.
3. Verificação de código morto no CI.
4. Testes baseados em propriedades no porteiro e nas permissões do molde.
5. Fuzzing da API a partir do contrato OpenAPI.
6. Teste no navegador dos fluxos críticos.
7. Testes de mutação no porteiro e na separação entre clientes.
8. Benchmark das instruções para agentes, com fatias reais. Depois, cortar o que não melhora
   o resultado.

Cada ferramenta nova exige uma decisão em `docs/decisoes/`.

## Para retomar

Com os itens 1 a 4 resolvidos, a próxima sessão roda a primeira fatia real. Para preencher o
pedido em conjunto, basta pedir antes. Frase para abrir a sessão:

> Leia `docs/PROXIMOS_PASSOS.md` e rode a primeira fatia real da etapa C.
