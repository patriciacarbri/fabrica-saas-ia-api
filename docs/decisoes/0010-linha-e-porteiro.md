# 0010. Linha assistida e porteiro

- **Situação:** proposta, aguarda a revisão da Patricia no PR da etapa C
- **Data:** 2026-12-29
- **Decidido por:** Claude, a partir do plano e do pedido de rigor da Patricia

## Contexto

A etapa C liga as estações 2 a 7. Era preciso escolher onde ficam as regras e em que o
porteiro confia.

## Decisão

- Python com PyYAML e jsonschema, já usados.
- O porteiro copia só arquivos comuns da pasta de trabalho para um clone limpo. Nunca roda
  Git na pasta de trabalho e recusa links.
- **Lista do que pode mudar**, e não do que é proibido: código, testes, contrato e
  documentação. Todo o resto é trava, inclusive a configuração de qualquer ferramenta.
- São recusados: tipo de arquivo inesperado no código e caracteres invisíveis ou de controle.
- Pedem aprovação: teste existente alterado ou removido, teste pulado, aviso silenciado,
  migration que altera ou perde dados, contas, permissões, separação entre clientes,
  auditoria e configuração. Em `config/api.py`, onde fica a autenticação da API inteira, só
  registrar o módulo novo dispensa aprovação.
- Também pedem aprovação: rota sem autenticação, SQL direto, execução de comandos, acesso à
  rede, leitura do ambiente e HTML sem escape.
- A aprovação exige motivo e vale só para as mudanças apresentadas.
- Duas revisões, com lista fixa: os critérios da fatia e oito itens de segurança. Item sem
  resposta invalida a revisão, e uma falha devolve a fatia.
- Depois de três falhas, a fatia fica parada até a Patricia aprovar.
- Cenários reservados são YAML executado por HTTP. O construtor só recebe o critério que
  falhou.
- `verificar.sh` ganhou busca de segredos (gitleaks 8.30.1), dependências vulneráveis
  (osv-scanner 2.8.1), quebra de contrato (oasdiff 1.46.0) e os avisos que o SonarQube Cloud
  já apontou (`avisos-sonar.sh`).
- As dependências da linha têm versão e hash travados em `linha/requirements.txt`, gerado de
  `requirements.in` com o uv.

## Evidência

- CONFIRMADO: os itens de segurança citam o OWASP API Security Top 10:2023 e o Top 10:2025.
  Fontes: https://owasp.org/API-Security/editions/2023/en/0x11-t10/ e
  https://owasp.org/Top10/2025/, consultados em 2026-12-29.
- INFERIDO: a ligação entre cada item e os riscos citados.
- INFERIDO: `avisos-sonar.sh` imita as regras do Sonar por expressão regular, a partir das
  linhas que ele apontou. Não é a regra original.
- OPINIÃO: a lista do que pode mudar é mais segura, porque um arquivo novo e inesperado já
  nasce protegido.

## Consequências

- Uma tabela nova exige registrar o app em `settings.py`, então a primeira fatia de cada
  módulo pede uma aprovação. Reavaliar se virar aprovação automática.
- A busca por código perigoso é textual: reduz o risco, mas não detecta código disfarçado.
- A linha confere se a revisão está completa, não se ela é honesta.
- Os cenários reservados só cobrem o que passa pela API. Tela depende dos testes visíveis,
  da revisão e do roteiro do PR.
