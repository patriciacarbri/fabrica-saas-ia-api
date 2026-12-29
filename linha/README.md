# Linha assistida

Leva um pedido aceito até o PR, uma fatia por vez. A linha entrega a tarefa, confere o
resultado e para sempre que a decisão for da Patricia. Quem faz a tarefa pode ser qualquer
plugin, IA ou pessoa: as regras são as mesmas.

## Preparar (uma vez)

1. `pip install --require-hashes -r linha/requirements.txt`, com Python 3.13.
2. A pasta da ferramenta que você vai usar: veja `oficina/README.md`.
3. `git config core.hooksPath .githooks`, na fábrica e em cada serviço: procura segredos antes de
   cada commit.
4. `gh auth status` deve mostrar a sua conta. A ferramenta nunca recebe esse acesso.

## Usar

```bash
python3 -m linha.assembly novo <servico>      # lê pedidos/<servico>.yaml e cria a pasta

# O plano
python3 -m linha.assembly oficina ~/projetos/<servico> --ferramenta <pasta>
python3 -m linha.assembly conferir ~/projetos/<servico>
python3 -m linha.assembly aprovar-plano ~/projetos/<servico>

# Cada tarefa da fatia S1. Repita os dois até sair o PR
python3 -m linha.assembly oficina ~/projetos/<servico> S1 --ferramenta <pasta>
python3 -m linha.assembly conferir ~/projetos/<servico> S1

python3 -m linha.assembly tarefa ~/projetos/<servico> S1    # mostra a tarefa e as pastas
python3 -m linha.assembly resumo ~/projetos/<servico>       # tentativas e aprovações
```

Você pode usar uma ferramenta diferente em cada tarefa. É melhor que quem revisa não seja quem
construiu.

## As tarefas de uma fatia

| Tarefa | Resultado | Bloqueia se |
|---|---|---|
| `testes` | Testes novos | mexer em arquivo existente ou deixar critério sem teste |
| `cenarios` | Cenários reservados | faltar critério |
| `construir` | Código | o porteiro, `verificar.sh` ou um cenário reservado recusar |
| `revisar-correcao` | Cada critério, com evidência | faltar item, houver falha ou achado crítico ou alto |
| `revisar-seguranca` | Oito itens de segurança, com evidência | o mesmo |

Depois da última revisão, a linha abre o PR. O merge é seu.

## Quando a linha para

- **Arquivo protegido, teste falhando ou revisão com falha:** volta para `construir`, com o
  motivo. De um cenário reservado, só vai o critério. O detalhe fica para você em
  `painel/execucoes/<servico>/relatorios`.
- **Mudança sensível ou código perigoso:** pede a sua aprovação.
- **Trabalho feito ou alterado fora da oficina:** pede a sua aprovação.
- **Três falhas:** a fatia fica parada até você aprovar a continuação.

Olhe os arquivos citados em `painel/execucoes/<servico>/fatias/S1/trabalho` e rode
`python3 -m linha.assembly aprovar ~/projetos/<servico> S1 "motivo"`. A aprovação vale só para
aquele conteúdo, e o motivo aparece no PR.

## Cenários reservados

Ficam em `~/projetos/<servico>-cenarios` (mude com `--cenarios`), nunca dentro do serviço.
Guarde essa pasta em outro repositório privado:

```bash
cd ~/projetos/<servico>-cenarios && git init -b main && git add . && git commit -m "Cenários"
gh repo create <servico>-cenarios --private --source . --push
```

## Verificar a linha

```bash
python3 -m pip install --require-hashes -r linha/requirements-dev.txt   # em um ambiente virtual
python3 -m unittest discover -s linha/tests -t .
ruff check linha oficina && ruff format --check linha oficina && mypy && vulture
linha/mutacao.sh   # altera cada trava e confere se algum teste percebe
```

## Instruções que valem a pena

Uma instrução para agentes só fica se comprovar melhora. Com a fatia na primeira tentativa de
construir:

```bash
python3 -m linha.benchmark ../<servico> S1 <numero> --ferramenta <pasta>
```

A linha constrói a fatia cinco vezes com a instrução e cinco sem, julga cada resultado com as
mesmas travas e diz se a diferença pode ser acaso. São dez execuções da ferramenta: confira o
custo antes. `--help` lista as instruções e os números.
