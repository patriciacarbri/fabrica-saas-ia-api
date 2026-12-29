# Painel

A linha grava aqui, em `execucoes/<servico>/`, só na sua máquina:

- `registro.jsonl`: cada passo, com data, fatia e resultado;
- `estado.json`: plano, aprovações e em que ponto cada fatia está;
- `relatorios/`: detalhe dos cenários reservados que falharam;
- `fatias/`: cópias de trabalho e tarefas.

`python3 -m linha.assembly resumo <pasta do serviço>` mostra tentativas, falhas e aprovações.
