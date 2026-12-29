# 0006. Pedido em YAML, validado por JSON Schema

- **Situação:** proposta, aceita com o merge da etapa A
- **Data:** 2026-12-29
- **Decidido por:** Claude, para avaliação da Patricia

## Contexto

O pedido é escrito por uma pessoa e lido por um programa. Pedido incompleto não
pode entrar na linha.

## Decisão

- Um arquivo YAML por serviço, com comentários que orientam o preenchimento.
- Estrutura validada por JSON Schema 2020-12. O que o esquema não expressa
  (papel não declarado, identificador repetido) fica no domínio.
- Duas dependências: PyYAML e jsonschema.
- Testes com `unittest`, da biblioteca padrão.

## Evidência

Consultado em 2026-12-29:

- CONFIRMADO: `yaml.load` pode executar funções Python em conteúdo não confiável,
  e `safe_load` limita o resultado a objetos simples. O leitor deriva do
  `SafeLoader`. Fonte: https://pyyaml.org/wiki/PyYAMLDocumentation
- CONFIRMADO: `iter_errors` devolve todos os erros, não só o primeiro. Fonte:
  https://python-jsonschema.readthedocs.io/en/stable/validate/
- OPINIÃO: YAML é mais fácil de preencher que JSON, que não aceita comentários, e
  que TOML, que fica confuso com listas aninhadas.

## Consequências

- Campo repetido é recusado, porque o PyYAML manteria só o último, sem aviso.
- Listas vazias são aceitas em `dados_pessoais` e `integracoes`, mas o campo é
  obrigatório: a ausência precisa ser declarada.
- Critérios têm identificador (`F1`, `C1`) para a etapa C ligar cada um a um teste.
- O campo `teto_gasto_usd` saiu em 2026-12-29: controlar o gasto de uma ferramenta não é
  papel da fábrica (decisão 0011).
