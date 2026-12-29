# Plano da fábrica de software

> Status: **proposta, aguardando aprovação**. Nada foi construído.
> Data: 2026-12-29. Fontes consultadas nesta data.
> Rótulos: **CONFIRMADO** (está na documentação), **INFERIDO** (deduzido dela), **OPINIÃO** (recomendação nossa).

## 1. O que é

Uma linha de produção que recebe um **pedido** padronizado e entrega um serviço SaaS testado, revisado e pronto para publicar. O resultado do projeto é a fábrica, não um produto.

Só o **molde** muda conforme o tipo de produto. Este plano cobre o molde `saas-web`. O molde `ia-dados` vem depois, usando a mesma linha.

**Critério de sucesso:** dois pedidos diferentes passam pela mesma linha sem que a linha precise mudar entre um e outro.

## 2. Decisões já tomadas

| # | Decisão | Consequência |
|---|---|---|
| D1 | Backend em Django com Django Ninja | Usuários, sessões, permissões e painel administrativo já vêm no Django |
| D2 | Hospedagem em VPS, sem AWS | Nada depende de serviço de nuvem específico nem de S3 |
| D3 | O projeto `vibe-coding` serve só como referência de **ideias** | Nenhum trecho, arquivo, nome ou texto dele entra aqui (seção 3) |
| D4 | A fábrica mora neste repositório | O `data-squad` continua separado e é usado como ferramenta |

## 3. Regra de origem do código

O autor do projeto de referência não autorizou o uso de trechos. Portanto:

1. A construção parte **deste plano** e da documentação oficial, nunca daquele código.
2. As sessões de construção são novas e rodam em container sem acesso à pasta `vibe-coding`.
3. Na revisão, qualquer semelhança de estrutura ou texto com a referência é tratada como defeito.

As ideias gerais aproveitadas são práticas comuns de engenharia: separar quem constrói de quem publica, declarar necessidades sem citar a nuvem, usar a mesma verificação local e no CI, e fazer migrations compatíveis com a versão anterior.

## 4. Como a linha funciona

```
pedido → fatiar → cenários → construir → verificar → revisar → PR → [você: merge] → [você: publicar]
            ↑                     ↑___________|  até 3 tentativas
         [você: aprova o plano]
```

| Estação | Entrada | Saída | Só passa se |
|---|---|---|---|
| 1. Receber | Pedido | Pedido validado | Todos os campos obrigatórios estão preenchidos |
| 2. Fatiar | Pedido | Lista de fatias pequenas, com critérios de aceite | **Você aprova** |
| 3. Cenários | Fatia | Testes visíveis e cenários reservados | Cada critério tem ao menos um teste |
| 4. Construir | Fatia e testes visíveis | Código em uma branch | Verificação local verde |
| 5. Verificar | Branch | Resultado de testes, segurança e cenários reservados | Tudo verde |
| 6. Revisar | Diferença de código | Achados com evidência | Nenhum achado alto ou crítico |
| 7. Entregar | Branch aprovada | PR com resumo, custo e como testar | **Você faz o merge** |

### O pedido

Arquivo único por serviço, validado por esquema:

- problema, usuários e papéis
- funcionalidades, cada uma com critérios de aceite testáveis e casos de erro
- dados pessoais tratados e por quanto tempo ficam guardados
- integrações externas
- fora de escopo
- teto de gasto e nível de risco

### Quem faz cada estação

OPINIÃO: usar os agentes que o `data-squad` já tem, em vez de criar outros. O prompt original previa cinco agentes novos; quatro já têm equivalente.

| Papel no prompt | Agente existente |
|---|---|
| construtor | `backend-engineer` e `frontend-engineer` |
| testador | `qa-engineer` |
| revisor de segurança | `security-reviewer` |
| revisor de especificação | `code-reviewer` |
| especificador | Falta. Vira uma skill desta fábrica, que preenche o pedido com você |

## 5. O molde `saas-web`

| Peça | Escolha | Situação |
|---|---|---|
| Django | **5.2 LTS** (5.2.20) | CONFIRMADO: suporte até abril de 2028. A 6.1 é mais nova, mas termina antes, em dezembro de 2027. A 6.2 LTS está prevista para abril de 2027 [1][2] |
| Django Ninja | 1.8.0 | CONFIRMADO: declara suporte ao Django 5.2 [3] |
| Python | 3.13 | CONFIRMADO: aceito pelo Django 5.2 [4] |
| PostgreSQL | 18 | CONFIRMADO: o Django 5.2 aceita a versão 14 ou superior [5] |
| Cadastro e login | django-allauth | CONFIRMADO: declara suporte ao Django 5.2 [6]. OPINIÃO: evita escrever autenticação própria |
| Frontend | React com TypeScript, cliente gerado do contrato OpenAPI | OPINIÃO |
| Arquivos | Disco da VPS, pela interface de armazenamento do Django | CONFIRMADO: é o padrão do Django [7]. Trocar depois é configuração, não reescrita (INFERIDO) |
| Tarefas em segundo plano | Fora do molde inicial | Entra quando um pedido precisar, com fila no próprio PostgreSQL |

O molde já nasce com cadastro, login, separação entre clientes, papéis, registro de auditoria, testes, CI e publicação. Um pedido só acrescenta o que é específico do serviço.

### Separação de dados entre clientes

É o maior risco de um SaaS, por isso tem duas camadas:

1. **Aplicação:** toda consulta é filtrada pelo cliente da sessão autenticada, nunca por um valor enviado na requisição.
2. **Banco:** segurança por linha do PostgreSQL. Se a aplicação esquecer o filtro, o banco recusa.

Cuidados que a documentação exige:

- CONFIRMADO: superusuários e papéis com `BYPASSRLS` ignoram a regra, e o dono da tabela também, salvo com `FORCE ROW LEVEL SECURITY` [8]. A aplicação usa um papel sem esses poderes, e as migrations usam outro.
- CONFIRMADO: a OWASP recomenda limitar o cliente atual à transação, porque conexões são reaproveitadas [9].

## 6. Hospedagem em VPS

| Necessidade | Solução |
|---|---|
| Aplicação e banco | Containers com Docker Compose |
| HTTPS | Proxy reverso com certificado automático |
| Arquivos enviados | Volume em disco, servido só após checar permissão |
| Backup | Cópia diária, cifrada, de banco e arquivos para **outro provedor**, por SFTP. Não exige S3 |
| Restauração | Testada antes do primeiro cliente e depois todo mês |
| Teste e produção | Separados. O ideal são duas VPS |

**Limite aceito:** uma VPS é um ponto único de falha, e a publicação pode ter alguns segundos de interrupção. Serve para validar os primeiros clientes, não para prometer alta disponibilidade.

**Publicar** é um comando que só você executa: backup → migration → nova versão → teste de saúde → volta automática à anterior se falhar. A credencial da VPS não fica no GitHub nem no container do agente.

## 7. Autonomia com segurança

### Quem tem acesso a quê

| Ambiente | Tem | Não tem |
|---|---|---|
| Container do agente | Código da fatia, banco de teste, chave de LLM com teto | Credencial do GitHub, da VPS, cenários reservados, pastas pessoais |
| Porteiro (script fora do container) | Permissão de enviar branch e abrir PR | Credencial de produção |
| Você | Merge e publicação | |

O isolamento é por **container**, não só pelas permissões do Claude Code. CONFIRMADO: a documentação diz que o sandbox do Bash não é uma barreira de segurança e recomenda container ou máquina virtual [10], e que regras de negação não cobrem todas as formas de chamar um programa [11]. A rede do container só libera os destinos necessários.

### Regras e como são garantidas

| Regra | Garantia | Fonte |
|---|---|---|
| O agente não encerra com testes falhando | Stop hook, com o CI como segunda barreira | CONFIRMADO: o hook cede após 8 bloqueios seguidos sem uso de ferramenta [12] |
| O agente não altera as próprias travas | Arquivos montados como somente leitura, e o porteiro recusa branch que os modifique | OPINIÃO |
| O agente não envia para a `main` | Não tem credencial do GitHub | INFERIDO |
| Rota pública só em lista explícita | Autenticação global e teste que falha se surgir rota fora da lista | CONFIRMADO: o Ninja permite desligar por rota com `auth=None` [13], daí o teste |
| Um cliente não acessa dados de outro | Segurança por linha e testes que tentam ler, alterar e apagar | [8][9] |
| Gasto limitado | Teto por execução e limite na conta do provedor | CONFIRMADO: `--max-budget-usd` usa estimativa e pode divergir da cobrança [14] |
| Não enfraquecer testes | O porteiro acusa teste removido, pulado ou alterado, e isso exige sua aprovação | OPINIÃO |
| Contrato da API não quebra sem aviso | Comparação do OpenAPI com a versão anterior no CI | OPINIÃO |

### Cenários reservados

Ficam em **outro repositório privado** e são executados pelo porteiro contra a aplicação no ar, de fora para dentro. O construtor recebe só o critério que falhou, nunca o cenário.

Eles não podem rodar no CI do próprio serviço: o agente escreve código que o CI executa, e assim conseguiria lê-los (INFERIDO).

### Limite do GitHub gratuito

CONFIRMADO: em repositório privado, o plano gratuito não oferece proteção de branch, regras nem ambientes [15][16]. O desenho acima funciona mesmo assim, porque o agente nunca recebe credencial do GitHub. A disciplina de conferir o CI antes do merge continua sendo sua.

### A esteira

Um script simples: pega a próxima fatia, abre um container limpo, executa e registra. O estado fica em arquivo, então uma queda não perde o trabalho.

Ela para e chama você quando: falha 3 vezes na mesma fatia, atinge o teto de gasto, precisa de algo fora do pedido ou toca em autenticação, permissões, pagamento, dados pessoais ou migration destrutiva.

**Ponto de atenção:** CONFIRMADO: o modo `--bare`, que ignora hooks, será o padrão do `claude -p` no futuro [17]. A versão do Claude Code fica fixada, e um teste confirma que os hooks estão ativos antes de cada execução.

## 8. Estrutura do repositório

```
CLAUDE.md            regras curtas da fábrica
docs/decisoes/       uma decisão por arquivo, com fonte e data
docs/prompts/        prompts originais
pedidos/             modelo do pedido e pedidos recebidos
moldes/saas-web/     serviço-base copiado a cada pedido
linha/               porteiro, esteira e verificações
ambiente/            container do agente e regras de rede
painel/              registro de execuções e resumo
```

Cada serviço produzido vive em **repositório próprio**. Os cenários reservados também.

## 9. Etapas

Cada etapa termina em PR, com evidência, e só avança com o seu ok.

| Etapa | Entrega | Pronto quando |
|---|---|---|
| **A. Base** | CLAUDE.md, modelo do pedido com validação e registro de decisões | Pedido incompleto é recusado |
| **B. Molde** | Serviço-base com login, separação entre clientes, testes e CI | Sobe localmente com um comando, e os testes de separação passam |
| **C. Linha assistida** | Container, porteiro, cenários reservados e revisões, acionados por você | Uma fatia vai do pedido ao PR |
| **D. Prova das travas** | Falhas introduzidas de propósito | Todas bloqueadas, com a saída registrada |
| **E. Dois pedidos** | Agendamento e controle de assinaturas | O segundo passa sem mudar a linha |
| **F. Publicação** | Comando de publicar, backup e restauração | Volta de versão e restauração testadas em VPS de teste |
| **G. Esteira** | Execução em sequência, sem acompanhamento | Os números da seção 10 sustentam |

**Falhas da etapa D:** rota sem autenticação, vazamento entre clientes, segredo falso no código, quebra de contrato, teste enfraquecido e tentativa de alterar uma trava. A quinta falha do prompt original, piora na resposta da IA, fica para o molde `ia-dados`.

## 10. Quando dar mais autonomia

Medido por fatia: tentativas, custo, tempo, retrabalho após sua revisão e defeitos que escaparam.

Para ligar a esteira (metas iniciais, OPINIÃO, a calibrar na etapa E):

- pelo menos 10 fatias entregues no modo assistido
- 8 em cada 10 PRs aceitos sem retrabalho
- nenhum defeito de segurança ou de separação entre clientes descoberto depois do merge

Se os números piorarem, a fábrica volta ao modo assistido.

## 11. Riscos

| Risco | Tratamento |
|---|---|
| A fábrica vira um projeto sem fim, e nenhum serviço sai | O molde só recebe o que os dois pedidos usarem |
| Vazamento entre clientes | Duas camadas, testes em todo PR e revisão sua |
| Agente induzido por conteúdo externo | Rede restrita e container sem credenciais valiosas |
| Custo de LLM imprevisível | Teto por fatia, limite na conta e medição desde a etapa C |
| Perda da VPS | Backup em outro provedor, com restauração testada |
| Você vira o gargalo da revisão | Fatias pequenas e PR com roteiro de teste |

**Custos recorrentes:** uso de LLM, uma ou duas VPS, espaço de backup, domínio e envio de e-mail. Não estimamos valores: o custo por fatia será medido na etapa C.

## 12. Fora da primeira versão

- cobrança automática
- molde `ia-dados`
- várias nuvens, Kubernetes e alta disponibilidade
- aplicativo móvel
- publicação automática em produção
- atualização automática dos serviços quando o molde mudar

## 13. Perguntas em aberto

Nenhuma impede a etapa A. Sem resposta, vale o padrão.

| Pergunta | Padrão |
|---|---|
| Teto de gasto por fatia? | Definido após medir as primeiras, com limite baixo na conta |
| Qual provedor de VPS, e com quanta memória? | Linux com Docker, sem recurso exclusivo do provedor |
| Provedor de LLM dos serviços? | Nenhum no molde `saas-web` |
| A licença Apache 2.0 deste repositório é intencional? | Mantida. Reavaliar antes de torná-lo público, pois permite reuso por terceiros |

## 14. O que não foi verificado

- A combinação exata de versões da seção 5 rodando junta. Isso será provado na etapa B.
- A edição vigente do OWASP Top 10 para LLM. O prompt cita a de 2026, o menu do site a menciona, mas a página principal ainda lista os itens de 2025. Confirmar no molde `ia-dados`. As demais estão confirmadas: Top 10:2025, API Security 2023 e ASVS 5.0.0.

## Fontes

1. https://endoflife.date/django (não oficial, usada para as datas de suporte)
2. https://www.djangoproject.com/download/
3. https://pypi.org/project/django-ninja/
4. https://docs.djangoproject.com/en/5.2/faq/install/
5. https://docs.djangoproject.com/en/5.2/ref/databases/
6. https://pypi.org/project/django-allauth/
7. https://docs.djangoproject.com/en/5.2/ref/files/storage/
8. https://www.postgresql.org/docs/current/ddl-rowsecurity.html
9. https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html
10. https://code.claude.com/docs/en/sandboxing
11. https://code.claude.com/docs/en/permissions
12. https://code.claude.com/docs/en/hooks
13. https://django-ninja.dev/guide/authentication/
14. https://code.claude.com/docs/en/cli-reference
15. https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
16. https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments
17. https://code.claude.com/docs/en/headless
