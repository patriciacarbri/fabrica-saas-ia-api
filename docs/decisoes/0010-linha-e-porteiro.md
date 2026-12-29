# 0010. Linha assistida e porteiro

- **Situação:** proposta, aguarda a revisão da Patricia no PR da etapa C
- **Data:** 2026-12-29
- **Decidido por:** Claude, a partir do plano

## Contexto

A etapa C liga as estações 2 a 7. Era preciso escolher onde ficam as regras e o que o
porteiro confia.

## Decisão

- Python com a biblioteca padrão e o PyYAML, já usado. Sem framework de agentes.
- Papéis do plugin `data-squad` 0.7.0, montado somente leitura.
- O porteiro copia só arquivos comuns da pasta do agente para um clone limpo. Nunca roda
  Git na pasta dele e recusa links.
- **Lista do que pode mudar**, e não do que é proibido: código, testes, contrato e
  documentação. Todo o resto é trava.
- Pedem aprovação: teste existente alterado ou removido, teste pulado, aviso silenciado,
  migration que altera ou perde dados, contas, permissões, separação entre clientes,
  auditoria e configuração. Em `config/api.py`, onde fica a autenticação da API inteira, só
  registrar o módulo novo dispensa aprovação. A aprovação vale só para as mudanças apresentadas.
- Cenários reservados são YAML executado por HTTP, sem código gerado rodando fora do
  container.
- `verificar.sh` ganhou busca de segredos (gitleaks 8.30.1), dependências vulneráveis
  (osv-scanner 2.8.1), quebra de contrato (oasdiff 1.46.0) e os avisos que o SonarQube Cloud
  já apontou (`avisos-sonar.sh`).
- As dependências da linha têm versão e hash travados em `linha/requirements.txt`, gerado de
  `requirements.in` com o uv.

## Evidência

- CONFIRMADO por execução: cada verificação nova acusou um defeito plantado.
- CONFIRMADO por execução: num ensaio com respostas de agente escritas à mão, um defeito que
  passou nos testes visíveis foi pego pelo cenário reservado e corrigido na segunda tentativa.
- INFERIDO: `avisos-sonar.sh` imita as regras do Sonar por expressão regular, a partir das
  linhas que ele apontou. Não é a regra original.
- OPINIÃO: a lista do que pode mudar é mais segura, porque um arquivo novo e inesperado já
  nasce protegido.

## Consequências

- Uma tabela nova exige registrar o app em `settings.py`, então a primeira fatia de cada
  módulo pede uma aprovação. Reavaliar se virar aprovação automática.
- Os cenários reservados só cobrem o que passa pela API. Tela depende dos testes visíveis,
  da revisão e do roteiro do PR.
