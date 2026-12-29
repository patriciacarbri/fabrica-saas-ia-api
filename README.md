# Fábrica de software

Linha de produção que recebe um pedido padronizado e entrega um serviço SaaS testado e
revisado. O produto deste repositório é a fábrica, não um serviço.

A fábrica é **agnóstica**: ela define o padrão, e qualquer plugin, IA ou pessoa que fizer o
trabalho se enquadra nele. Ela não chama IA nem pede chave de API.

> **Situação:** em construção. A linha foi ensaiada com um programa de teste e um PR simulado.
> Falta a primeira fatia real. Veja `docs/PROXIMOS_PASSOS.md`.

## Como funciona

```
pedido → plano → testes → cenários reservados → construir → revisar → PR → merge
           ↑                                        ↑__________|            ↑
     você aprova                              volta se falhar           você decide
```

1. Você descreve o serviço em um **pedido**.
2. A linha entrega uma **tarefa** por vez, em formato único.
3. A ferramenta que você escolher faz a tarefa na **oficina**, um container restrito.
4. A linha confere o resultado e para quando a decisão é sua.
5. No fim de cada fatia, sai um PR. O merge e a publicação são sempre seus.

## O que é preciso

- Linux com Git, Python 3.13 e Docker com Compose. O Docker precisa aceitar redes no modo
  `isolated`.
- `gh`, conectado à sua conta do GitHub.
- A pasta da ferramenta que fará as tarefas: veja `oficina/README.md`.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r linha/requirements.txt
```

## Criar um serviço

1. Preencha o pedido, com o roteiro de `pedidos/ESPECIFICAR.md`:
   ```bash
   cp pedidos/modelo.yaml pedidos/<servico>.yaml
   python3 -m linha.intake pedidos/<servico>.yaml
   ```
2. Crie o serviço a partir do molde. O comando mostra como criar o repositório privado dele:
   ```bash
   python3 -m linha.assembly novo <servico>
   ```
3. Faça o plano, confira e aprove:
   ```bash
   python3 -m linha.assembly oficina ~/projetos/<servico> --ferramenta <pasta>
   python3 -m linha.assembly conferir ~/projetos/<servico>
   python3 -m linha.assembly aprovar-plano ~/projetos/<servico>
   ```
4. Para cada fatia, repita os dois comandos até sair o PR:
   ```bash
   python3 -m linha.assembly oficina ~/projetos/<servico> S1 --ferramenta <pasta>
   python3 -m linha.assembly conferir ~/projetos/<servico> S1
   ```

O serviço é criado ao lado da pasta da fábrica. Os exemplos supõem `~/projetos`. Quando a linha
parar, `linha/README.md` explica o motivo e o que fazer.

## Segurança

- A oficina começa sem rede e não alcança sua máquina, o GitHub nem os cenários reservados.
- Arquivos protegidos são recusados. Mudanças sensíveis e código perigoso pedem aprovação.
- Trabalho feito ou alterado fora da oficina também pede aprovação.
- Nada chega ao PR sem passar por testes, busca de segredos, cenários reservados e duas
  revisões.

Os limites conhecidos estão em `docs/decisoes/0009-oficina-restrita.md` e
`docs/decisoes/0010-linha-e-porteiro.md`.

## Onde está cada coisa

| Pasta | Conteúdo |
|---|---|
| `pedidos/` | Modelo do pedido, validação e roteiro |
| `linha/` | Tarefas, porteiro e verificações |
| `oficina/` | Container restrito e padrão para ferramentas |
| `moldes/src/` | Serviço-base copiado a cada pedido |
| `painel/` | Registro das execuções, só na sua máquina |
| `docs/` | Plano, decisões, próximos passos e prompts originais |

## Verificar a fábrica

```bash
python3 -m unittest discover -s linha/tests -t .   # regras da linha
python3 oficina/testar.py                          # limites da oficina
moldes/src/verificar.sh                            # molde
```

Para mudar a fábrica, leia antes `CLAUDE.md` e `docs/PLANO_FABRICA.md`.

## Licença

Apache 2.0. Veja `LICENSE`.
