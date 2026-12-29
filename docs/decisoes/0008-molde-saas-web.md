# 0008. Como o molde saas-web foi construído

- **Situação:** proposta, aceita com o merge da etapa B
- **Data:** 2026-12-29
- **Decidido por:** Claude, para avaliação da Patricia

## Contexto

A etapa B transforma a seção 5 do plano em um serviço que roda. A combinação de
versões, listada no plano como não verificada, precisava ser provada.

## Decisão

- **Cliente é uma organização.** Uma pessoa pode participar de várias, com os
  papéis proprietário, administrador ou membro. Entra por convite enviado ao
  e-mail, que só vale para aquele e-mail confirmado, uma vez, por 3 dias.
- **Dois papéis no banco:** `app_owner` cria tabelas e `app_user` só lê e grava
  dados. O registro de auditoria não pode ser alterado nem apagado por `app_user`.
- **Contexto por transação:** cada requisição informa ao banco a pessoa e a
  organização, e isso acaba com a transação.
- **Confirmação de e-mail e troca de senha por código**, sem links.
- **Uma só verificação,** `verificar.sh`, usada localmente e no CI.
- **TypeScript 5.9**, e não 7.1, porque o gerador do cliente da API exige a 5.
- **Dependências além do plano:** `gunicorn` (servidor), `email-validator`
  (exigida pelo tipo de e-mail do Pydantic), `openapi-fetch` e
  `openapi-typescript` (cliente gerado do contrato), `react-router` (rotas).

## Evidência

Consultado em 2026-12-29, nas versões instaladas:

- CONFIRMADO: Django 5.2.20, Django Ninja 1.8.0, django-allauth 65.23.4, Python
  3.13 e PostgreSQL 18 rodam juntos. Prova: `moldes/src/verificar.sh`.
- CONFIRMADO: o dono da tabela não passa pela segurança por linha, salvo com
  `FORCE`. Não usamos `FORCE`, para que migrations de dados e backup funcionem. A
  aplicação nunca se conecta como dono. Fonte:
  https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- CONFIRMADO: o Django Ninja transforma exceções em resposta, e a transação de
  `ATOMIC_REQUESTS` seria confirmada mesmo com erro. O tratador de erros a desfaz.
  Fonte: `ninja/operation.py`, versão 1.8.0.
- CONFIRMADO: o `openapi-typescript` 7.13.0 declara compatibilidade com
  TypeScript 5. Fonte: https://www.npmjs.com/package/openapi-typescript
- OPINIÃO: convites, embora não citados no plano, são o mínimo para que papéis
  tenham utilidade.

## Consequências

- Toda tabela com dados de clientes precisa da operação
  `isolate_by_organization`. Um teste acusa a falta.
- Excluir uma pessoa ainda não é possível, só desativar. Um pedido que trate
  dados pessoais vai exigir isso.
