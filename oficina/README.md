# Oficina

Container restrito onde uma ferramenta faz a tarefa da vez. Serve para qualquer plugin, IA ou
programa. A fábrica define os limites, e a ferramenta se enquadra.

| Tem | Não tem |
|---|---|
| Cópia do serviço, sem histórico do Git | GitHub, VPS, Docker e SSH |
| Banco de teste descartável | Cenários reservados |
| Dependências do serviço já instaladas | Pastas pessoais, sua sessão e serviços da sua máquina |
| Destinos de rede que a ferramenta declarar | Qualquer outro acesso à internet |

## Como uma ferramenta se enquadra

Crie uma pasta **fora deste repositório e do serviço**, com:

| Arquivo | O que é |
|---|---|
| `Dockerfile` | Instala a ferramenta. Começa com `ARG OFICINA` e `FROM ${OFICINA}`. Para instalar, pode usar `USER root`: na execução, isso não vale |
| `comando.sh` | O que executar. Recebe a estação em `$ESTACAO` |
| `rede` | Destinos permitidos, um por linha. Vazio significa sem rede |
| `segredos/` | Opcional, só se a ferramenta exigir. Um arquivo por segredo |

Dentro da oficina:

| Caminho | Conteúdo | Acesso |
|---|---|---|
| `/tarefa/TAREFA.md` | O que fazer | leitura |
| `/tarefa/esquema.json` | Formato da resposta, quando houver | leitura |
| `/work` | O serviço | escrita só em `testes` e `construir` |
| `/saida/resposta.json` | A resposta | escrita |
| `/saida/consumo.json` | Opcional: `{"tokens": 1200}`. Aparece em `resumo` | escrita |
| `/run/secrets/<nome>` | Os segredos da própria ferramenta | leitura |
| `/opt/fabrica/check.sh` | Verificações para rodar antes de terminar | leitura |

Se o terminal for interativo, a ferramenta também será.

Para guardar um segredo sem que ele passe pela tela, pelo histórico do terminal ou por uma
conversa:

```bash
python3 -m linha.secret_store <pasta da ferramenta> <nome>
```

O programa pede o valor, grava só para o seu usuário e recusa pasta dentro de um repositório
Git. Se a ferramenta só aceitar variável de ambiente, leia o arquivo no `comando.sh`.

Sem terminal interativo, a linha oculta os segredos no que a ferramenta imprime. Com ele, a tela
é da ferramenta, e nada é ocultado.

**Atenção:** quem está na oficina consegue ler os segredos da própria ferramenta e enviar dados
aos destinos liberados. A linha recusa o trabalho se achar o segredo nos arquivos, mas não
reconhece um valor disfarçado. Libere só o indispensável, e use um segredo exclusivo, com
limite e prazo.

## Testar

`python3 oficina/testar.py` usa uma ferramenta hostil para provar os limites. Também roda no CI.
