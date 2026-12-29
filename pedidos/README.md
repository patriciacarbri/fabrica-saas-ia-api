# Pedidos

Um pedido é um arquivo YAML que descreve um serviço. É a única entrada da
fábrica: pedido incompleto não entra na linha.

1. Copie o modelo: `cp pedidos/modelo.yaml pedidos/meu-servico.yaml`
2. Troque cada `[PREENCHER]`. Os comentários do modelo explicam os campos, e
   `ESPECIFICAR.md` traz um roteiro de perguntas.
3. Na raiz do repositório, valide: `python3 -m linha.intake pedidos/meu-servico.yaml`

O comando lista os problemas com o caminho de cada campo. Primeiro confere o
preenchimento. Quando ele está certo, confere a coerência: papéis não declarados
e identificadores repetidos.

| Código de saída | Significado |
|---|---|
| 0 | Pedido aceito |
| 1 | Pedido recusado, com a lista de problemas |
| 2 | Arquivo ausente ou ilegível |

Um exemplo completo está em `linha/tests/fixtures/pedido_completo.yaml`.

**O que o validador não avalia:** se um critério de aceite é bom ou se o
problema vale a pena. Ele confere preenchimento e coerência. O conteúdo é
avaliado por você ao aprovar as fatias.

Requisitos: Python 3.13 ou superior e os pacotes de `linha/requirements.txt`.
