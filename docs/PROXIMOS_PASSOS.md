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
- Segundo fator de autenticação.

## Lacunas dos princípios de engenharia

A situação de cada regra está no `README.md`. O que ainda falta:

1. Rodar `python3 -m linha.benchmark` com uma ferramenta real e cortar as instruções sem
   melhora comprovada. Depende dos itens 2 a 4 acima.
2. Medir o consumo de tokens em uma fatia real.
3. Testes de mutação na separação entre clientes. Cada alteração exige o banco, e hoje isso
   deixaria o CI lento demais.
4. Trocar objetos simulados por integração real nos testes da linha.

## Para retomar

Com os itens 1 a 4 resolvidos, a próxima sessão roda a primeira fatia real. Para preencher o
pedido em conjunto, basta pedir antes. Frase para abrir a sessão:

> Leia `docs/PROXIMOS_PASSOS.md` e rode a primeira fatia real da etapa C.
