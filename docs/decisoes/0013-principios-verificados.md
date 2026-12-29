# 0013. Verificar os princípios de engenharia por máquina

- **Situação:** proposta, aguarda a revisão da Patricia no PR
- **Data:** 2026-12-29
- **Decidido por:** Patricia pediu os quatro princípios. As ferramentas são escolha do Claude

## Contexto

O README declarava lacunas nos quatro princípios. Arquitetura, código morto e qualidade dos
testes dependiam de alguém lembrar.

## Decisão

| Regra | Verificação | Dependência nova, só de desenvolvimento |
|---|---|---|
| Limites de importação | Teste próprio no Python, regra nativa do lint no frontend | nenhuma |
| Tipos e lint da linha | `mypy` estrito e `ruff` | as mesmas do molde |
| Código morto | `vulture` e `knip` | as duas |
| Propriedades | `hypothesis` | uma |
| Fuzzing | `schemathesis`, a partir do contrato | uma |
| Mutação | `mutmut`, só nas regras puras | uma |
| Navegador | Playwright, em pasta e imagem próprias | uma |
| Instruções e tokens | `linha/benchmark`, com o teste exato de Fisher | nenhuma |

Escrever um fuzzer ou uma ferramenta de mutação próprios custaria mais do que mantê-los. Para os
limites de importação, 40 linhas bastam e já cobrem as aplicações futuras.

## Evidência

Consultado em 2026-12-29:

- CONFIRMADO: o fuzzing achou três defeitos no molde. Caractere nulo em um nome e `offset` acima
  do limite do banco davam erro 500, e endereço inválido da API respondia em HTML. Corrigidos,
  com testes em `test_routes.py`.
- CONFIRMADO: a mutação achou regras sem teste. Ninguém conferia que o porteiro continua a
  inspecionar depois de uma recusa, nem que a marca de sensível do plano chega a ele. O código
  estava certo, e os testes foram criados.
- CONFIRMADO: `schemathesis` testa a aplicação sem subir um servidor. Fonte:
  https://schemathesis.readthedocs.io/en/stable/guides/python-apps/
- CONFIRMADO: `mutmut` 3 altera só o que está dentro de funções. Fonte:
  https://github.com/boxed/mutmut
- CONFIRMADO: as licenças permitem o uso (MIT, BSD, ISC, Apache 2.0 e MPL 2.0). Fonte: páginas
  dos pacotes em https://pypi.org e https://www.npmjs.com
- OPINIÃO: 5% é um limite razoável para dizer que uma instrução melhora o resultado.

## Consequências

- Expressões regulares e listas do porteiro ficam fora de função, e a mutação não as altera.
- O teste no navegador é protegido como as outras travas: um agente não o altera.
- O sorteio das entradas é fixo: o mesmo código recebe sempre o mesmo resultado. Em troca, uma
  entrada fora do sorteio só aparece quando o código, o contrato ou a ferramenta mudar.
- O benchmark custa dez execuções da ferramenta por instrução.
- A imagem do navegador é grande e deixa a primeira verificação mais lenta.
