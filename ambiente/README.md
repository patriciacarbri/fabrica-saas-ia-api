# Ambiente do agente

Container onde o agente trabalha. A linha o cria e apaga a cada execução.

| Tem | Não tem |
|---|---|
| Cópia do serviço, sem histórico do Git | Acesso ao GitHub, à VPS ou ao Docker |
| Banco de teste descartável | Cenários reservados |
| Chave do modelo, com teto | Pastas pessoais e outros projetos |
| Dependências já instaladas | Internet, exceto `api.anthropic.com` |

Verificações e hooks pertencem ao root, e o agente não é root. Antes de cada trabalho, o
container prova, sem custo, que os hooks estão ativos. Se não estiverem, nada roda.

## Chave do modelo

Crie uma chave **só para a fábrica** no [Claude Console](https://platform.claude.com), em
um workspace próprio com limite de gasto. O teto da linha é uma estimativa: o limite do
Console é a garantia. Guarde a chave sem passá-la por uma conversa:

```bash
mkdir -p ~/.config/fabrica && install -m 600 /dev/null ~/.config/fabrica/agente.env
nano ~/.config/fabrica/agente.env    # uma linha: ANTHROPIC_API_KEY=...
```

O agente consegue ler essa chave, porque precisa dela. Por isso ela é exclusiva, tem
limite e a rede não oferece para onde enviá-la, a não ser a própria API.

## Testar

`ambiente/testar.sh` prova o isolamento e as travas, sem LLM. Também roda no CI.
Rode ao mudar a versão do Claude Code, em `linha/assembly/adapters/agent_container.py`.
