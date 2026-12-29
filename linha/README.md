# Linha assistida

Leva um pedido aceito até o PR, uma fatia por vez. Cada comando é acionado pela
Patricia, e a linha para sempre que a decisão for dela.

## Preparar (uma vez)

1. `pip install --require-hashes -r linha/requirements.txt`
2. Chave do modelo: veja `ambiente/README.md`.
3. `gh auth status` deve mostrar a sua conta. O agente nunca recebe esse acesso.

## Usar

```bash
python3 -m linha.assembly novo <servico>                       # lê pedidos/<servico>.yaml
#   cria a pasta ao lado da fábrica e mostra como criar o repositório privado
python3 -m linha.assembly fatiar ~/projetos/<servico>          # propõe as fatias
python3 -m linha.assembly aprovar-plano ~/projetos/<servico>
python3 -m linha.assembly executar ~/projetos/<servico> S1     # até o PR
python3 -m linha.assembly resumo ~/projetos/<servico>          # custo e tentativas
```

Quando a linha parar pedindo aprovação, olhe os arquivos citados em
`painel/execucoes/<servico>/fatias/S1/clone` e rode
`python3 -m linha.assembly aprovar ~/projetos/<servico> S1 "motivo"`. A aprovação só
vale para aquelas mudanças. Se os arquivos citados mudarem, ela pede de novo.

`executar` retoma de onde parou, sem pagar outra vez pelo que já foi construído.
`--teto` limita cada execução do agente (padrão: US$ 5). O total respeita
`teto_gasto_usd`, do pedido.

## O que acontece em `executar`

| Estação | Quem | Bloqueia se |
|---|---|---|
| Testes | `qa-engineer` | mexer em arquivo existente ou deixar critério sem teste |
| Cenários reservados | agente sem papel | faltar critério |
| Construir | `backend-engineer`, `frontend-engineer` | as verificações falharem |
| Porteiro | script | mudar arquivo protegido; mudança sensível pede aprovação |
| Verificar | `verificar.sh` do serviço | qualquer verificação falhar |
| Reservados | script, com o serviço no ar | algum critério não for atendido |
| Revisar | `code-reviewer`, `security-reviewer` | achado crítico ou alto |
| Entregar | script | não faz merge: o PR é seu |

O construtor tem três tentativas. De um cenário reservado, ele só fica sabendo o critério
que falhou. O detalhe fica para você em `painel/execucoes/<servico>/relatorios`.

## Cenários reservados

Ficam em `~/projetos/<servico>-cenarios` (mude com `--cenarios`), nunca dentro do serviço.
Guarde essa pasta em outro repositório privado:

```bash
cd ~/projetos/<servico>-cenarios && git init -b main && git add . && git commit -m "Cenários"
gh repo create <servico>-cenarios --private --source . --push
```
