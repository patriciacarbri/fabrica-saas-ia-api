# 0005. Arquitetura hexagonal, código em inglês e documentação em português

- **Situação:** aceita (seção 2 do plano)
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

Todo código da fábrica precisa seguir o mesmo padrão, seja da linha ou dos
serviços.

## Decisão

- Arquitetura hexagonal: `domain` contém as regras e não importa bibliotecas
  externas, `application` define as portas e `adapters` as implementa.
- Código em inglês. Documentação, mensagens ao usuário e chaves do pedido em
  português do Brasil, porque o pedido é um documento escrito por pessoas.
- Os nomes de pasta definidos na seção 8 do plano ficam como estão.

## Evidência

- Não há documentação oficial de "clean code": o termo vem de um livro.
  Como referência oficial de estilo em Python, vale a PEP 8:
  https://peps.python.org/pep-0008/
- OPINIÃO: na linha, um arquivo por camada basta. Mais pastas só quando houver
  mais código.

## Consequências

- A árvore `src` da seção 8 (`components`, `hooks`, `pages`) descreve o frontend.
  O molde separa os dois lados, conforme confirmado pela Patricia em 2026-12-29:
  - `moldes/src/frontend/src`: a árvore da seção 8
  - `moldes/src/backend/src`: Django em arquitetura hexagonal
