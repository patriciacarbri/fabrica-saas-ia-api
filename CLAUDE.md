# Fábrica de software

Linha de produção que recebe um pedido padronizado e entrega um serviço SaaS
testado e revisado. O produto deste repositório é a fábrica, não um serviço.
O desenho completo está em `docs/PLANO_FABRICA.md`: leia a seção da etapa em
que estiver trabalhando.

## Comandos

```bash
python3 -m linha.intake pedidos/<servico>.yaml   # valida um pedido
python3 -m unittest discover -s linha/tests -t . # testes da linha
moldes/src/verificar.sh                          # todas as verificações do molde
moldes/src/avisos-sonar.sh .                     # avisos que o Sonar já apontou
python3 oficina/testar.py                        # limites do container restrito
python3 -m linha.assembly --help                 # linha assistida (linha/README.md)
linha/mutacao.sh                                 # os testes percebem mudanças nas travas?
python3 -m linha.benchmark --help                # uma instrução para agentes melhora o resultado?
```

## Regras

- **Origem do código:** não abra, leia nem pesquise a pasta `vibe-coding`. O
  autor não autorizou o uso. Construa a partir do plano e da documentação oficial.
- **Etapas:** cada etapa do plano termina em PR. Não comece a seguinte sem o ok
  da Patricia. Merge e publicação são sempre dela.
- **Fábrica agnóstica:** ela define o padrão, e qualquer plugin, IA ou pessoa se enquadra.
  Não cite ferramenta ou fornecedor em `linha/`, `oficina/`, `moldes/`, `pedidos/` ou
  `painel/`, nem crie exceção para uma delas.
- **Linha e molde separados:** o que é específico de um serviço vai no pedido ou
  no serviço, nunca em `linha/`. Se um pedido exigir mudar a linha, pare e avise.
- **Testes:** não apague, pule nem enfraqueça um teste para ele passar. Correção
  de defeito começa por um teste que o reproduz.
- **Evidência:** consulte a documentação oficial da versão em uso. Classifique
  como CONFIRMADO, INFERIDO ou OPINIÃO. Sem fonte, diga que não há.
- **Decisões:** toda escolha técnica duradoura vira um arquivo em
  `docs/decisoes/`, copiado de `0000-modelo.md`.
- **Segredos:** nunca peça, mostre ou escreva um. Siga `moldes/src/SEGREDOS.md`.
- **README geral:** `README.md` precisa bastar para outra pessoa criar um serviço. Mudou o
  uso, a estrutura ou um requisito, atualize-o no mesmo PR.
- **Dependências:** só com necessidade justificada em uma decisão.

## Convenções

- Documentação, mensagens ao usuário e chaves do pedido em português do Brasil.
  Código (nomes, módulos, comentários) em inglês.
- Tabela com dados de clientes segue o roteiro de `moldes/src/README.md`, na seção
  "Separação entre clientes".
- Peça avaliação da Patricia ao tocar em autenticação, permissões, pagamento,
  dados pessoais, migration destrutiva ou nas travas da fábrica.
