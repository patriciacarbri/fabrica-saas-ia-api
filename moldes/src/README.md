# Serviço SaaS

Serviço-base com cadastro, login, separação entre clientes, papéis, convites e
registro de auditoria. Backend em Django com Django Ninja, frontend em React com
TypeScript e banco PostgreSQL.

## Rodar

Só exige Docker:

```bash
docker compose up --build --wait
```

| Endereço | O que é |
|---|---|
| http://localhost:5173 | Aplicação |
| http://localhost:8025 | E-mails enviados, com os códigos de confirmação |
| http://localhost:5173/api/v1/docs | Documentação da API, só no ambiente local |
| http://localhost:5173/admin/ | Painel administrativo |

Para entrar no painel, crie um usuário com
`docker compose exec backend python manage.py createsuperuser`.

Se seu usuário do Linux não for o 1000 (veja com `id -u`), rode antes
`export HOST_UID=$(id -u) HOST_GID=$(id -g)`.

`docker compose down` para tudo e mantém os dados. Com `--volumes`, apaga também
os dados locais.

## Verificar

```bash
./verificar.sh
```

Roda estilo, análise de segurança do código, tipos, código morto, testes, contrato, subida
completa e busca de segredos, dependências vulneráveis e quebra de contrato em
relação à `main`. O CI executa este mesmo arquivo.

Os testes também conferem os limites de importação, enviam entradas inesperadas a toda rota do
contrato, alteram as regras de permissão para ver se algum teste percebe e percorrem o caminho
principal em um navegador real.

`avisos-sonar.sh` acusa os avisos que o SonarQube Cloud já apontou antes. Se surgir
um novo no PR, corrija a causa e acrescente a regra ali.

## Segredos

Leia `SEGREDOS.md` antes de criar um. Depois de clonar, ligue a conferência que roda antes de
cada commit:

```bash
git config core.hooksPath .githooks
```

## Estrutura

```
backend/src/config          configuração, rotas e formato único de erro
backend/src/shared          contexto de acesso ao banco e segurança por linha
backend/src/accounts        usuário (cadastro e login são do django-allauth)
backend/src/organizations   domain, application e adapters (hexagonal)
backend/src/audit           registro de auditoria
browser/                    teste do caminho principal em um navegador real
contract/openapi.json       contrato da API, gerado do backend
database/                   criação dos papéis do banco
frontend/src                components, layout, hooks, contexts, modules, pages,
                            services, shared e utils
```

## Separação entre clientes

Cada cliente é uma organização. Há duas camadas independentes:

1. **Aplicação:** todo repositório filtra pela organização da sessão.
2. **Banco:** a segurança por linha do PostgreSQL recusa o que escapar.

### Criar uma tabela com dados de clientes

1. Dê ao modelo uma `ForeignKey` para `organizations.Organization`.
2. Na migration, inclua `isolate_by_organization("nome_da_tabela")`, de
   `shared.database`.
3. No repositório, receba `organization_id` e filtre por ele.
4. Na rota, obtenha a organização com `current_actor(request)`, nunca da requisição.

Se o passo 2 faltar, `test_every_tenant_table_has_row_security` falha.

### Cuidados

- Uma tabela **sem** ligação com a organização não é isolada nem acusada pelo
  teste. Hoje são assim as contas de usuário e as tabelas do Django.
- As migrations rodam com o papel `app_owner`, que não passa pela segurança por
  linha. A aplicação usa `app_user`. A rota `/api/v1/health` responde 503 se a
  aplicação estiver com um papel que possa burlar a regra.
- O painel administrativo não mostra dados de clientes, porque não escolhe
  organização.

## Mudar a API

Depois de alterar uma rota, atualize o contrato e o cliente do frontend:

```bash
docker compose run --rm -T backend python manage.py export_openapi_schema \
  --api config.api.api --indent 2 > contract/openapi.json
docker compose run --rm -T frontend npm run generate-api
```

Rota nova exige organização ativa. Para abrir uma exceção, declare `auth` na rota
e inclua-a na lista de `backend/tests/test_routes.py`.

## Ainda não faz

- Publicação, HTTPS e arquivos estáticos fora do ambiente local
- Exclusão de conta a pedido da pessoa (LGPD). Hoje só é possível desativar
- Segundo fator de autenticação
- Teste de ponta a ponta automatizado no navegador
