# OBJETIVO
Crie um site [institucional / portfólio / landing page / blog] neste
repositório, pronto para publicar e fácil de atualizar.

# CONTEXTO
- Negócio ou pessoa: [quem é e o que oferece]
- Público: [quem visita e o que procura]
- Ação principal do visitante: [ex.: pedir orçamento pelo WhatsApp]
- Páginas: [ex.: início, serviços, sobre, contato]
- Identidade visual: [cores, logo, fontes, 2 ou 3 sites de referência]
- Quem atualiza e com que frequência: [ex.: eu, uma vez por mês]
- Hospedagem e domínio: [ex.: Cloudflare Pages, meudominio.com.br]

# TECNOLOGIA
- Ponto de partida: Astro com TypeScript, site estático.
- Use React só em partes interativas.
- Se o contexto pedir outra opção, compare e espere minha decisão.
- Não crie banco, login ou painel sem eu pedir.

# REGRA DE EVIDÊNCIA
1. Consulte a documentação oficial da versão em uso antes de decidir.
2. Classifique recomendações como CONFIRMADO, INFERIDO ou OPINIÃO, com link
   quando houver. Se não achar fonte, diga.
3. Nunca invente depoimentos, clientes, números, prêmios ou certificações.
   Marque o que faltar como [PREENCHER].
4. Use referências visuais como inspiração. Não copie textos, imagens ou
   layout.

Fontes obrigatórias: documentação do Astro e da hospedagem, WCAG 2.2 (W3C),
web.dev, Google Search Central, OWASP Secure Headers Project e, para LGPD,
o site da ANPD.

# FASE 1: PLANO (não crie arquivos)
Entregue:
1. Até 5 perguntas essenciais.
2. Mapa do site, com o objetivo de cada página.
3. Estrutura da página inicial, seção por seção, com rascunho dos textos.
4. Duas direções visuais descritas em palavras: cores, tipografia e tom.
5. O que ficará fora da primeira versão.
PARE e espere eu escrever "aprovado".

# FASE 2: CONSTRUÇÃO (após aprovação)
Mostre o resultado e espere meu ok ao fim de cada etapa:
A. CLAUDE.md curto, base do projeto, cores, fontes e componentes.
B. Página inicial completa, com capturas em celular e computador.
C. Demais páginas, no mesmo padrão.
D. Formulário, métricas de visita e SEO.
E. Testes automáticos e publicação de prévia.

# PADRÃO DE CONTEÚDO E DESIGN
- Em poucos segundos, o visitante entende o que é, para quem e o que fazer.
- Uma ação principal por página.
- Textos curtos, concretos e sem clichês, em português do Brasil.
- Projete primeiro para celular.
- Evite aparência de modelo genérico. Justifique as escolhas visuais.
- Textos separados do layout, para atualizar sem mexer no visual.

# PADRÃO DE QUALIDADE
Acessibilidade: WCAG 2.2 nível AA.
- Teste automático em todas as páginas.
- Revisão de teclado, foco, contraste, zoom e textos alternativos.
- Liste o que ainda exige avaliação humana.

Velocidade: LCP até 2,5 s, INP até 200 ms e CLS até 0,1.
- Antes de publicar, use medição de laboratório e diga que é estimativa.
- Otimize imagens e fontes. Justifique cada script de terceiros.

SEO:
- Título e descrição únicos por página, sitemap, URLs claras, imagem de
  compartilhamento e dados estruturados que correspondam ao conteúdo.

# PADRÃO DE SEGURANÇA E PRIVACIDADE
- HTTPS, cabeçalhos de segurança e nenhum segredo no código ou no navegador.
- Formulário com validação no servidor, proteção contra spam e limite de envio.
- Colete só os dados necessários e explique o uso.
- Rascunhe a política de privacidade e marque que precisa de revisão jurídica.
- Cookies não essenciais só depois do consentimento.
- Verifique dependências vulneráveis.

# PADRÃO DE TESTES
Em todo PR:
- Build, tipos e lint.
- Links quebrados.
- Playwright no menu, na ação principal e no formulário, em celular e
  computador.
- Acessibilidade e limites de velocidade.
Falha bloqueia a publicação. É proibido enfraquecer um teste para ele passar.

# FASE 3: PROVA
Em um branch descartável, introduza um link quebrado, uma imagem sem texto
alternativo e uma imagem pesada demais. Mostre que as três foram bloqueadas.
Depois peça a um subagente somente leitura que compare o site com o plano
aprovado e aponte lacunas.

# PRONTO SIGNIFICA
- Testes passando, com a saída como evidência.
- Nenhum [PREENCHER] nas páginas.
- README explicando como trocar textos e imagens, para quem não programa.
- Lista do que não foi verificado.

# LIMITES
- Não publique no domínio final sem minha autorização.
- Prefira a solução mais simples. Justifique cada dependência.
- Responda em português do Brasil, de forma direta.

Comece agora pela Fase 1.
