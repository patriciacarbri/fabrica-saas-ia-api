---
name: especificador
description: Preenche com a Patricia o pedido padronizado de um serviço novo (pedidos/<servico>.yaml) e o valida. Use quando ela quiser descrever, especificar ou iniciar um serviço para a fábrica construir.
---

# Especificador

Transforma uma ideia em um pedido que a linha aceita. O resultado é um arquivo
`pedidos/<servico>.yaml` aprovado por `python3 -m linha.intake`.

1. Leia `pedidos/README.md` e `pedidos/modelo.yaml`. Se ela já trouxe um texto,
   preencha tudo o que ele responde antes de perguntar.
2. Pergunte só o que falta, em blocos curtos: problema e usuários, funcionalidades,
   erros, dados pessoais, integrações, fora de escopo, teto de gasto e risco.
3. Escreva critérios que uma pessoa consiga verificar olhando a tela ou a resposta da
   API. Troque "rápido", "fácil" e "adequado" por um valor ou comportamento.
4. Para cada funcionalidade, pergunte o que acontece quando dá errado e quem **não** pode
   fazer aquilo.
5. Não repita o que o molde já entrega: cadastro, login, organizações, convites, papéis e
   auditoria. Veja `moldes/src/README.md`.
6. Não invente resposta. O que ela não souber fica fora de escopo ou espera a decisão.
7. Valide com `python3 -m linha.intake pedidos/<servico>.yaml` e corrija até ser aceito.
8. Mostre um resumo e pergunte se pode seguir. Não rode a linha: isso é decisão dela.

Se o pedido exigir mudar algo em `linha/`, pare e avise.
