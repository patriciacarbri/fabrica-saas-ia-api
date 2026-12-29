# 0007. Ambientes separados e um repositório por serviço

- **Situação:** aceita
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

O plano dizia, na seção 6, que só a Patricia publica e, na seção 7, que uma
esteira coloca em produção. Também não dizia mais onde cada serviço mora.

## Decisão

- Existe um ambiente de teste separado do de produção. Toda versão passa pelo de
  teste antes.
- Publicar em produção é sempre uma ação da Patricia. Nenhuma automação faz isso.
- Cada serviço produzido tem repositório próprio. Este contém só a fábrica e o
  molde.

## Evidência

Decisão da Patricia. Não depende de fonte externa.

## Consequências

- Teste e produção têm banco, arquivos e credenciais próprios. Dado real de
  cliente não vai para o ambiente de teste.
- O molde precisa funcionar sozinho depois de copiado, com testes e CI próprios.
- Os detalhes da publicação são definidos na etapa F.
