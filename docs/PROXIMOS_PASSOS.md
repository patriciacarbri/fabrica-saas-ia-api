# Onde paramos e próximos passos

> Atualizado em 2026-12-29.

## Situação

| Etapa | Situação |
|---|---|
| Plano, A e B | Na `main` |
| C. Linha assistida | [PR #8](https://github.com/patriciacarbri/fabrica-saas-ia-api/pull/8) aberto. Ensaiada sem LLM, falta a primeira fatia real |

A etapa C só fica pronta quando uma fatia for do pedido ao PR com o agente de verdade.

No PR #8, os três jobs do CI passam e o SonarCloud reprova por dois avisos (abaixo).

## O que a Patricia precisa fazer

1. [ ] Revisar o PR #8, principalmente o que o porteiro libera e o que pede aprovação. As
   escolhas estão em `docs/decisoes/0009` e `0010`.
2. [ ] Criar a chave do modelo, exclusiva e com limite de gasto (`ambiente/README.md`).
3. [ ] Escolher o primeiro pedido pequeno e o teto de gasto. A skill `especificador` ajuda.
4. [ ] Criar os repositórios privados do serviço e dos cenários (`linha/README.md`).
5. [ ] Commitar as edições de `docs/PLANO_FABRICA.md`. Elas só existem nesta máquina.

6. [ ] Avaliar os dois avisos do SonarCloud e, se concordar, marcá-los como aceitos lá.

### Avisos do SonarCloud no PR #8

| Aviso | Avaliação |
|---|---|
| `ambiente/travas/fake_api.py:51`, HTTP sem criptografia | Falso positivo: imitação da API, só dentro do container |
| `ambiente/teste_rede.py:19`, endereço vindo da linha de comando | Falso positivo: é o teste que tenta furar o bloqueio de rede |

Os três avisos do PR #7 foram corrigidos e viraram regras em `moldes/src/avisos-sonar.sh`.

## O que ainda falta no molde

- Exclusão de conta a pedido da pessoa (LGPD). Hoje só é possível desativar.
- Teste no navegador dentro do CI. Foi executado à mão na etapa B.
- Segundo fator de autenticação.

## Para retomar

Com os itens 1 a 4 resolvidos, a próxima sessão roda a primeira fatia real. Para preencher o
pedido em conjunto, basta pedir antes. Frase para abrir a sessão:

> Leia `docs/PROXIMOS_PASSOS.md` e rode a primeira fatia real da etapa C.
