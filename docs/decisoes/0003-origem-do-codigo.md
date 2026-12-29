# 0003. Origem do código

- **Situação:** aceita (D3 e seção 3 do plano)
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

O projeto `vibe-coding` inspirou ideias da fábrica, mas o autor não autorizou o
uso de trechos.

## Decisão

Nenhum trecho, arquivo, nome ou texto dele entra aqui. A construção parte do
plano e da documentação oficial.

## Evidência

Regra definida pela Patricia no plano. Não depende de fonte externa.

## Consequências

- O plano pede sessões de construção em container sem acesso à pasta. Esse
  container só nasce na etapa C.
- **Exceções registradas:** as etapas A e B foram construídas fora de container. A
  da etapa B foi aprovada pela Patricia em 2026-12-29: instalações, testes e
  aplicação rodaram em containers que só enxergam este repositório, e os arquivos
  foram escritos por fora. A pasta não foi aberta nem pesquisada nas sessões, mas
  o acesso não estava bloqueado tecnicamente.
- A etapa C, que cria o container, também foi escrita fora dele, nas mesmas condições.
  A partir dela, o código dos serviços é construído no container.
- Semelhança com a referência encontrada em revisão é tratada como defeito.
