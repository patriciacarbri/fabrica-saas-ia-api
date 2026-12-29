# Segredos

Segredo é tudo o que dá acesso: senha, chave, token, certificado ou endereço com senha.

## Regras

1. Segredo nunca entra no Git, na imagem do container, no frontend, em log, em mensagem ou em
   instrução para IA.
2. Cada segredo é um arquivo em `/run/secrets`, entregue só ao container que precisa dele.
   Fora do ambiente local, a aplicação **não inicia** se ele vier por variável de ambiente.
3. Cada ambiente tem os seus. Os valores do `compose.yaml` só servem para a sua máquina.
4. Todo segredo tem o menor acesso possível e está na tabela abaixo. Sem registro, o CI reprova.
5. A cópia de referência fica em um gerenciador de senhas, com acesso só de quem precisa.
6. Apareceu onde não devia, mesmo por um minuto? Está vazado. Revogue.

## Registro

Nunca escreva o valor aqui.

| Segredo | Para que serve | Se vazar | Como trocar |
|---|---|---|---|
| `SECRET_KEY` | Assina sessões e códigos | Permite forjar sessões | Copie o atual para `SECRET_KEY_PREVIOUS`, só então grave o novo, e reinicie. Em vazamento, **não** use o anterior: todos entram de novo |
| `SECRET_KEY_PREVIOUS` | Aceita sessões antigas durante uma troca | O mesmo | Apague o arquivo depois da troca |
| `DB_PASSWORD` | Acesso da aplicação ao banco | Leitura e alteração dos dados | `ALTER ROLE` no banco, troque o arquivo e reinicie |
| `EMAIL_HOST_PASSWORD` | Envio de e-mail | Mensagens falsas em nome do serviço | Gere outra no provedor, troque o arquivo e reinicie |

Troque também quando alguém com acesso sair e quando o provedor exigir.

## Criar

Gere valores aleatórios, sem mostrá-los na tela:

```bash
umask 077 && python3 -c "import secrets; print(secrets.token_urlsafe(48))" > <arquivo>
```

## Se um segredo vazar

1. **Revogue** no provedor. Apagar o commit não resolve: alguém pode já ter copiado.
2. **Troque** por um novo e reinicie o serviço.
3. **Investigue** nos registros do provedor se foi usado, desde quando e para quê.
4. **Limpe** o arquivo e o log. Reescrever o histórico do Git costuma ser desnecessário
   depois da revogação. Para o CI voltar a passar, inclua em `.gitleaksignore` só o
   `Fingerprint` que `segredos.sh` mostrou, em um PR revisado pela Patricia.
5. **Registre** o que houve e a trava que faltou. Se houve acesso a dados pessoais, avalie com
   o jurídico a comunicação à ANPD e às pessoas.

## O que confere estas regras

| Trava | Quando |
|---|---|
| `.githooks/pre-commit` | Antes de cada commit. Ligue com `git config core.hooksPath .githooks` |
| `segredos.sh` | No CI e em `verificar.sh`: arquivos, histórico inteiro e registro |
| `shared/secret_files.py` | Ao iniciar a aplicação, e em cada linha de log |
