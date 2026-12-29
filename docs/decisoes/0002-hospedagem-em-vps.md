# 0002. Hospedagem em VPS ou máquina virtual, sem AWS

- **Situação:** aceita (D2 do plano)
- **Data:** 2026-12-29
- **Decidido por:** Patricia

## Contexto

Os primeiros serviços precisam de uma hospedagem simples, sem dependência de um
provedor de nuvem.

## Decisão

Containers com Docker Compose em uma máquina Linux. Nada pode depender de
serviço exclusivo de um provedor nem de S3. Arquivos ficam em disco, pela
interface de armazenamento do Django.

## Evidência

- CONFIRMADO: o armazenamento em disco é o padrão do Django. Fonte: https://docs.djangoproject.com/en/5.2/ref/files/storage/, consulta registrada no plano em 2026-12-29.
- INFERIDO: trocar o armazenamento depois é configuração, não reescrita.

## Consequências

- Uma máquina é um ponto único de falha, e a publicação pode ter segundos de
  interrupção. O limite foi aceito para validar os primeiros clientes.
- O provedor e o tamanho da máquina continuam em aberto (seção 13 do plano).
