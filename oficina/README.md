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
| `credenciais.env` | Opcional. Só se a ferramenta exigir. Use `chmod 600` |

Dentro da oficina:

| Caminho | Conteúdo | Acesso |
|---|---|---|
| `/tarefa/TAREFA.md` | O que fazer | leitura |
| `/tarefa/esquema.json` | Formato da resposta, quando houver | leitura |
| `/work` | O serviço | escrita só em `testes` e `construir` |
| `/saida/resposta.json` | A resposta | escrita |
| `/opt/fabrica/check.sh` | Verificações para rodar antes de terminar | leitura |

Se o terminal for interativo, a ferramenta também será.

**Atenção:** quem está na oficina consegue ler `credenciais.env` e enviar o código da fatia aos
destinos liberados. Libere só o indispensável, e use uma credencial exclusiva e limitada.

## Testar

`python3 oficina/testar.py` usa uma ferramenta hostil para provar os limites. Também roda no CI.
