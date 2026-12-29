# 0009. Oficina restrita

- **Situação:** proposta, aguarda a revisão da Patricia no PR da etapa C
- **Data:** 2026-12-29
- **Decidido por:** Patricia pediu restrição rigorosa e independência de ferramenta. O desenho
  é do Claude

## Contexto

Quem constrói pode errar ou seguir uma instrução maliciosa. O limite precisa valer para
qualquer ferramenta, sem depender das permissões que ela mesma oferece.

## Decisão

- Um container por tarefa, com usuário comum, sistema somente leitura, sem privilégios do
  Linux e sem nada da sessão da Patricia.
- Só `testes` e `construir` alteram o serviço. As outras tarefas recebem o código para leitura.
- Rede fechada por padrão. A ferramenta declara os destinos, um a um. Curinga, endereço IP,
  hospedagem de código e repositório de pacotes são recusados.
- A rede usa o modo `isolated`, para a ferramenta não alcançar serviços da máquina.
- A ferramenta é uma pasta com `Dockerfile`, `comando.sh` e `rede`. Os limites ficam no
  Compose da fábrica, e a ferramenta não os altera nem pedindo root na própria imagem.
- A linha guarda a impressão digital do que saiu da oficina. Trabalho feito por fora, ou
  alterado depois, para a linha e pede aprovação com motivo, que aparece no PR.

## Evidência

- CONFIRMADO: em rede `internal`, containers alcançam serviços da máquina, e o modo
  `isolated` impede isso. Fonte: https://docs.docker.com/engine/network/port-publishing/,
  consultado em 2026-12-29.
- CONFIRMADO por execução: `python3 oficina/testar.py`, com uma ferramenta hostil.

## Consequências

- Exige um Docker que aceite o modo `isolated`. Sem ele, a oficina não abre.
- Um container não é uma máquina virtual: uma falha no Docker ou no Linux pode furá-lo.
- Um destino liberado pode receber o código da fatia. Libere só o indispensável.
- Um programa com acesso à máquina, fora da oficina, poderia alterar os registros da linha.
  O CI e o merge da Patricia são as barreiras seguintes.
