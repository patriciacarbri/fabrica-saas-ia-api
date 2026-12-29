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

### Segredos

- Cada segredo é um arquivo fora do repositório, entregue só a quem precisa. Fora do ambiente
  local, o serviço não inicia se ele vier por variável de ambiente.
- A busca por segredos roda antes de cada commit e no CI, em todo o histórico. Ligue uma vez:
  `git config core.hooksPath .githooks`.
- Logs mascaram os valores, e todo segredo tem uso e troca documentados.
- Vazou? Revogue primeiro. O passo a passo está em `moldes/src/SEGREDOS.md`, e as fontes, em
  `docs/decisoes/0012-segredos.md`.

Os limites conhecidos estão em `docs/decisoes/0009-oficina-restrita.md` e
`docs/decisoes/0010-linha-e-porteiro.md`.

## Princípios de engenharia

Valem para a linha e para todo serviço que sai dela. Situação verificada no código em
2026-12-29: ✅ atende, 🟡 atende em parte, ❌ ainda não atende.

### 1. O caminho certo é o mais fácil

Tipos que impedem estados inválidos, módulos profundos com interfaces claras e nenhum código
morto ou API legada, para que agentes não copiem padrões errados.

| Regra | Situação | Evidência ou lacuna |
|---|---|---|
| Tipagem que impede estados inválidos | 🟡 | O molde exige tipos no backend e usa TypeScript estrito. A linha não tem verificação de tipos e guarda o andamento da fatia em um dicionário livre |
| Módulos profundos, interfaces claras | 🟡 | Domínio, portas e adaptadores separados. O cliente do frontend é gerado do contrato. Nada mede a profundidade |
| Sem código morto nem API legada | 🟡 | Uma varredura pontual achou um campo sem uso, já removido. No CI, só imports e variáveis locais sem uso são acusados |

### 2. Regras determinísticas

Lints personalizados e limites de importação acusam o problema antes da execução. O código se
regula, o resultado fica mais previsível e o consumo de tokens cai.

| Regra | Situação | Evidência ou lacuna |
|---|---|---|
| Lints personalizados | 🟡 | Porteiro, `avisos-sonar.sh`, teste de rotas e teste de tabelas sem isolamento. O código da linha não passa por lint no CI |
| Limites de importação | ❌ | A arquitetura hexagonal é só convenção: nada acusa um `domain` que importe o framework |
| Menos consumo de tokens | ❌ | Não é medido |

### 3. Teste do comportamento real

Integração e ponta a ponta antes de testes unitários, mais testes baseados em propriedades,
fuzzing e testes de mutação.

| Regra | Situação | Evidência ou lacuna |
|---|---|---|
| Integração em primeiro lugar | 🟡 | No backend do molde, 44 dos 48 testes não são de domínio puro e usam a aplicação ou o PostgreSQL real. Os testes da linha usam, em boa parte, objetos simulados |
| Ponta a ponta | 🟡 | Os cenários reservados usam o serviço no ar, por HTTP. Falta teste no navegador |
| Baseados em propriedades | ❌ | Não há |
| Fuzzing | ❌ | Não há |
| Mutação | ❌ | Não há |

### 4. Instruções para agentes só onde a máquina não alcança

O arquivo de instruções, seja qual for o nome que a ferramenta use, contém apenas o que uma
verificação determinística não consegue garantir. Cada instrução precisa de um benchmark que
comprove melhora no resultado. Sem melhora comprovada, ela sai.

| Regra | Situação | Evidência ou lacuna |
|---|---|---|
| Só o que a máquina não alcança | 🟡 | `CLAUDE.md` e os textos de `linha/assembly/tarefas/` são curtos, mas repetem regras que o porteiro já garante |
| Benchmark que comprove melhora | ❌ | Não há. Depende das primeiras fatias reais |

As lacunas estão em `docs/PROXIMOS_PASSOS.md`. Uma linha só muda para ✅ no PR que trouxer a
verificação correspondente.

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

MIT. Veja `LICENSE`.
