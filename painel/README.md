# Painel

A linha grava aqui, em `execucoes/<servico>/`, só na sua máquina:

- `registro.jsonl`: cada passo, com data, fatia, custo e resultado;
- `estado.json`: plano, aprovações e em que ponto cada fatia está;
- `relatorios/`: detalhe dos cenários reservados que falharam;
- `fatias/`: cópias de trabalho.

`python3 -m linha.assembly resumo <pasta do serviço>` mostra custo, construções e falhas.
O custo é a estimativa do Claude Code. O valor cobrado está no Console.
