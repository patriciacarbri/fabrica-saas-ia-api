# 0001. Backend em Django com Django Ninja

- **Situação:** aceita (D1 do plano)
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

Todo serviço do molde `saas-web` precisa de usuários, sessões, permissões e
painel administrativo.

## Decisão

Django 5.2 LTS com Django Ninja 1.8.0, Python 3.13 e PostgreSQL 18.

## Evidência

Consultas registradas na seção 5 do plano, em 2026-12-29:

- CONFIRMADO: o Django 5.2 tem suporte até abril de 2028. Fontes: https://www.djangoproject.com/download/ e https://endoflife.date/django (não oficial).
- CONFIRMADO: o Django Ninja 1.8.0 declara suporte ao Django 5.2. Fonte: https://pypi.org/project/django-ninja/
- CONFIRMADO: o Django 5.2 aceita Python 3.13 e PostgreSQL 14 ou superior. Fontes: https://docs.djangoproject.com/en/5.2/faq/install/ e https://docs.djangoproject.com/en/5.2/ref/databases/

## Consequências

- A combinação exata dessas versões ainda não rodou junta. Será provada na etapa B.
- Reavaliar quando a 6.2 LTS sair, prevista para abril de 2027.
