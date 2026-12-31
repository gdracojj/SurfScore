# Auditoria técnica e decisões de arquitetura

## Objetivo e escopo da auditoria

Este documento descreve a arquitetura observável no workspace em 31/12/2026 e avalia as escolhas de dados, código, persistência e operação. A análise foi feita por leitura dos arquivos presentes no repositório. Não representa certificação de disponibilidade, teste de carga, validação estatística da nota ou revisão de uma versão Git identificada: o workspace informado não tem commits locais e os arquivos aparecem como não rastreados. As afirmações abaixo devem ser verificadas contra os arquivos atuais antes de serem atribuídas a uma release.

## Resumo executivo

O SurfScore já forma um protótipo vertical: configura oito praias, chama duas fontes externas, grava respostas e metadados no MySQL, normaliza séries horárias e fornece uma interface local. O fluxo respeita separação entre payload de origem e colunas internas, mantém histórico por UUID e evita duplicação no grão Tratado.

As escolhas mais fortes são a preservação da Bruta antes da transformação, a idempotência explícita, a junção de fontes por chaves semânticas, o tratamento explícito de ausência e os limites físicos no banco. As principais lacunas são operacionais e de proveniência: o banco não tem estratégia evolutiva de migração, os resultados analíticos não são persistidos nem versionados, falhas sem resposta HTTP têm diagnóstico limitado, e não há teste/CI suficiente para proteger as invariantes. A nota aprovada ainda precisa de validação prática por praia.

## Arquitetura implementada

```text
                    configuracao/pontos.json
                              |
               +--------------+--------------+
               |                             |
       cliente/coletor marinho      cliente/coletor meteorológico
               |                             |
               +--------- mesma UUID --------+
                              |
          bruto_execucao_coleta e respostas Brutas
                 |                         |
       leitor/normalizador       leitor/normalizador
                 +----------+--------------+
                            |
           merge por ponto + UUID + horário UTC
                            |
                tratado_previsao_maritima
                            |
       score, ranking, janelas e resumo em memória
                            |
                   servidor HTTP local
```

### Sequência do pipeline

1. `codigo/coleta/leitor_pontos.py` lê pontos ativos do JSON. O arquivo mantém as referências geográficas; os parâmetros das requisições são montados por ponto e fonte.
2. `codigo/coleta/identificador_execucao.py` gera uma UUID por rodada. `metadados_execucao.py` organiza horários, estados, parâmetros e contagem.
3. Os clientes marinho e meteorológico consultam as APIs. O código contém timeout separado de conexão/leitura e retentativas. Os coletores associam cada resultado ao ponto.
4. O pipeline registra os metadados e as respostas HTTP nas tabelas Brutas. Os persistidores usam SQL parametrizado e transações próprias.
5. Os leitores recuperam as respostas persistidas. Normalizadores expandem arrays horários para linhas, traduzem chaves externas para nomes internos e convertem horários/unidades.
6. O normalizador meteorológico alinha medidas à série marinha por `id_ponto`, `id_execucao_previsao` e `previsto_em`. A relação esperada é um-para-um; o merge preserva as linhas marinhas e deixa meteorologia nula onde não há correspondência.
7. O verificador de qualidade relata inconsistências e ausências. A persistência Tratada faz inserção em lote respeitando o grão único.
8. A interface carrega a execução concluída mais recente e calcula nota e ranking em memória. O cálculo não grava uma fotografia analítica durável.

## Camadas e responsabilidades

| Camada | Tabelas/elementos | Responsabilidade | Limite observado |
|---|---|---|---|
| Bruta | `bruto_execucao_coleta`, `bruto_resposta_maritima`, `bruto_resposta_meteorologica` | Guardar execução, parâmetros, status HTTP, tentativa, ponto e corpo original; permitir auditoria e reprocessamento | Falhas de transporte sem status não viram linha de resposta; não há entidade por falha/tentativa sem HTTP |
| Tratada | `tratado_dimensao_ponto`, `tratado_previsao_maritima` | Cadastro e séries horárias tipadas, em UTC, com valores ausentes preservados | Não persiste relatório de qualidade separado; rejeição de inconsistência pode impedir a persistência do lote |
| Analítica | módulos `codigo/analise/` | Calcular score, ranking, janelas e resumo diário | Não há tabela `analitico_`; parâmetros e resultados não ficam vinculados a uma versão persistida |

As camadas são prefixos lógicos dentro do único banco `surfscore`, não bancos separados. O prefixo `tratado_` também contém a dimensão de pontos porque a convenção escolhida classifica dados cadastrais como tratados.

## Modelo de dados e invariantes

### `tratado_dimensao_ponto`

Cadastro de `id_ponto`, nome, município, latitude, longitude, orientação e flag ativo. O JSON de configuração contém a proveniência mais rica: estação INEA, URL de fonte e célula marinha previamente observada. O DDL não modela essa proveniência com colunas próprias. A orientação é resumida em `S`/`SE`; é uma aproximação, não uma geometria detalhada da costa.

### `bruto_execucao_coleta`

Uma linha representa a rodada e compartilha `id_execucao_previsao` entre as duas fontes. Registra começo/fim, estados geral e por fonte, parâmetros JSON, mensagem e contador. A separação de estados permite sucesso parcial. A semântica de `quantidade_registros_recebidos` deve ser afinada: a implementação conta resultados dos coletores, o que pode incluir falhas de transporte sem resposta HTTP e não equivale necessariamente a linhas persistidas.

### Respostas Brutas

As tabelas marinha e meteorológica guardam tentativa, ponto, UUID, coleta, status e `resposta_original_json`. O contrato mantém corpos JSON como enviados; corpos não JSON são encapsulados com texto e tipo de conteúdo. Uma chave única por UUID/ponto/tentativa torna a escrita repetida sem duplicação. Como conflito não substitui o registro anterior, uma reexecução não apaga evidência já guardada.

### `tratado_previsao_maritima`

Uma linha por ponto, timestamp previsto e UUID. As medidas principais são colunas tipadas e extras marinhos permanecem em JSON sob as chaves originais da API. Cinco medidas meteorológicas foram reservadas como colunas anuláveis para permitir ausência da fonte ou de um horário correspondente. `UNIQUE (id_ponto, previsto_em, id_execucao_previsao)` codifica o grão no banco, além da validação na aplicação.

### Chaves e integridade

O SQL declara PKs, FKs e `ON DELETE RESTRICT`/`ON UPDATE RESTRICT`. Há unicidade de tentativa Bruta e de previsão Tratada. CHECKs abrangem coordenadas, cronologia de execução, status HTTP e medidas físicas não negativas. Esses limites garantem plausibilidade estrutural, mas não qualidade de surfe; a semântica de direção e a validade da previsão dependem da API e do domínio.

Índices explícitos atendem consultas temporais de execução, respostas e previsão. A chave única da previsão começa por ponto e timestamp, favorecendo o grão definido. Não há evidência de plano de execução ou perfil de consultas que justifique outros índices; acrescentá-los sem medir pode elevar custo de escrita e armazenamento.

## Decisões de arquitetura: motivo, benefício e custo

### Um único MySQL com camadas lógicas

**Decisão:** manter um banco `surfscore`, separando etapas com prefixos `bruto_`, `tratado_`, `analitico_`.

**Motivo:** manter implantação simples e ainda tornar a semântica das tabelas legível. Isso também permite FKs entre execução, ponto, respostas e previsões sem atravessar bases distintas.

**Benefício:** operação local simples, trilha de ponta a ponta por UUID e constraints relacionais centralizadas.

**Custo/limite:** camadas compartilham permissões, ciclo de vida e capacidade do mesmo banco. Não existe isolamento físico de carga nem política de retenção demonstrada.

### Preservar payload e traduzir apenas na transformação

**Decisão:** payloads e nomes de origem ficam em inglês; colunas internas ficam em português; extras ficam em `variaveis_adicionais` JSON.

**Motivo:** conservar fidelidade e rastreabilidade da fonte, sem espalhar nomes externos pelo modelo interno.

**Benefício:** é possível reexaminar a resposta original e adicionar variável esparsa sem alterar imediatamente o DDL. A documentação de fontes mantém o mapeamento, por exemplo, `wave_height` → `altura_onda_m`.

**Custo/limite:** consultas, validação e índices sobre JSON são menos diretos. Variável que se torna central deve passar por decisão explícita para coluna tipada ou índice funcional/gerado compatível.

### Uma UUID por rodada e histórico imutável

**Decisão:** compartilhar uma UUID entre fontes e manter versões anteriores.

**Motivo:** correlacionar chamadas da mesma rodada, inclusive quando uma fonte falha, e distinguir previsões emitidas em coletas diferentes.

**Benefício:** reprocessamento pode ser identificado e a previsão anterior não é substituída por uma mais nova. A unicidade do grão impede duplicar a mesma execução.

**Custo/limite:** o banco cresce com cada rodada. Falta retenção/arquivamento aprovado e não há mecanismo para registrar, em tabela própria, todos os erros por ponto quando não houve HTTP.

### Bruta antes de Tratada

**Decisão:** persistir a resposta antes de ler, normalizar e gravar os dados tabulares.

**Motivo:** não perder a evidência recebida quando transformação ou validação falha, e permitir reprocessamento sem nova chamada externa.

**Benefício:** separa falha de coleta de falha de transformação e mantém payload original disponível.

**Custo/limite:** commits Brutos e Tratados são fronteiras separadas, não uma transação distribuída. O estado da rodada deve refletir falha posterior; procedimentos de replay e identificação da versão do normalizador precisam ser formalizados.

### Nulos em vez de imputação

**Decisão:** ausência de variável ou de correspondência vira `NULL`; não é substituída por zero nem interpolada.

**Motivo:** zero é medida válida para algumas variáveis e não pode representar indisponibilidade.

**Benefício:** cobertura e ausência permanecem visíveis; a nota pode retornar nula quando faltar entrada necessária.

**Custo/limite:** nota e ranking podem ter cobertura menor. A interface e os consumidores precisam diferenciar “sem dado” de “condição ruim”.

### Alinhamento por chave temporal e geográfica cadastrada

**Decisão:** juntar marinha e meteorologia por praia, UUID e timestamp UTC, com merge esquerdo da série marinha.

**Motivo:** cada fonte pode retornar arrays separados e células efetivas distintas; posição de array não é uma chave segura.

**Benefício:** impede associação acidental de horários e preserva todas as previsões marinhas quando a fonte meteorológica está ausente.

**Custo/limite:** correspondência pelo cadastro não prova equivalência espacial. `cell_selection=sea` reduz seleção em terra, mas modelos podem escolher coordenadas diferentes. Coordenadas efetivas estão no payload; falta uma representação normalizada por fonte/rodada para consulta e comparação direta.

### Score explícito e determinístico

**Decisão aprovada:** escala 0–10, seis componentes e pesos 25/15/15/15/15/15. A direção considera orientação do ponto; entradas necessárias ausentes resultam em nota nula.

**Motivo:** tornar a composição compreensível, com componentes interpretáveis e pesos documentados.

**Benefício:** o cálculo é repetível para os mesmos dados e parâmetros, e a regra de ausência evita converter desconhecido em zero.

**Custo/limite:** aprovação de pesos/faixas não é validação empírica. Altura total e altura de swell podem representar aspectos correlacionados; orientação cardeal simplifica a costa; o cálculo ainda é feito na leitura, sem versão analítica persistida. A validação local da tarefa 51 continua pendente.

### Docker Compose local

**Decisão:** empacotar app e MySQL em Compose, com healthcheck e portas em loopback.

**Motivo:** reduzir diferenças de ambiente e oferecer execução demonstrável localmente.

**Benefício:** serviços sobem juntos, a aplicação espera o banco saudável e não publica as portas em todas as interfaces do host.

**Custo/limite:** o entrypoint do MySQL só executa scripts de inicialização com volume novo. Não existe runner de migração para banco existente, scheduler, monitoramento ou garantia de produção.

### Usuário de aplicação com privilégio limitado

**Decisão:** conta da aplicação recebe SELECT, INSERT e UPDATE segundo o SQL de privilégios; o root é reservado à inicialização administrativa.

**Motivo:** reduzir as operações que o processo web pode executar no banco.

**Benefício:** o usuário de aplicação não precisa de DDL nem permissão de exclusão para o fluxo atual.

**Custo/limite:** UPDATE continua permitido; a política deve ser revisada quando novas operações surgirem. As credenciais de `.env` são configuração local e não devem ser copiadas para artefatos ou commits.

## Surf Score: escopo e pontos que a auditoria não valida

O perfil registrado em `documentacao/proposta_surf_score.md` usa altura total, altura/período/direção da ondulação e velocidade/direção do vento. Interpolação e limites parciais convertem os componentes em notas ponderadas. Mar flat abaixo do limite aprovado recebe zero quando os dados necessários estão disponíveis; ausência em qualquer entrada requerida resulta em nulo.

Essa auditoria confirma que há documentação e módulo de cálculo; ela não confirma que pesos predizem preferência real, que os limites servem a cada praia ou que o ranking melhora uma decisão de surfe. Para validar, é necessário formar observações datadas, comparáveis por praia e horário, medir cobertura e desempenho por praia e registrar aprovação de qualquer mudança. Não se deve apresentar a nota como medição local.

## Proveniência geográfica e limitações de fonte

O cadastro em `configuracao/pontos.json` atribui as coordenadas a estações de amostragem do INEA e alerta que elas não são necessariamente o pico. Orientações são referências cardeais com fontes citadas; Prainha tem nota explícita de que a orientação sul segue decisão registrada e ainda pede validação prática.

Os parâmetros e respostas mantêm coordenadas solicitadas/efetivas e unidades. A API meteorológica usa seleção automática padrão de modelo e o projeto evita inventar o nome dos modelos componentes quando a resposta não o informa. A comparação das séries por UUID/hora comprova alinhamento temporal, não equivalência espacial nem resolução suficiente para todos os picos.

## Riscos e recomendações priorizadas

| Prioridade | Lacuna observável | Efeito | Próxima decisão/ação concreta |
|---|---|---|---|
| Alta | Ausência de runner/versão para migrações existentes; Compose só inicializa volume novo | Alterações de esquema podem deixar instâncias antigas incompatíveis | Definir e documentar fluxo incremental seguro de migração e seu registro antes da próxima mudança de DDL |
| Alta | Falhas de transporte não têm resposta Bruta e mensagem individual durável | Diagnóstico por ponto/tentativa é incompleto; contador pode ser interpretado incorretamente | Definir entidade/estrutura de resultado por tentativa sem HTTP e separar contagens de respostas HTTP, falhas e linhas Tratadas |
| Alta | Nenhuma suíte representativa ou CI observada; só um arquivo sob `testes/` | Regressões em unidades, nulos, retries, alinhamento e idempotência podem escapar | Cobrir invariantes puras sem rede real e rodar integração MySQL controlada antes de automatizar entrega |
| Alta | Score ainda não validado com observações e não é persistido | Não há evidência de acurácia nem reprodução simples de notas históricas após mudança de código | Concluir validação da tarefa 51; depois decidir armazenamento analítico versionado com parâmetros e execução |
| Média | Coordenadas efetivas e metadados do modelo permanecem principalmente no JSON Bruto | Consultas analíticas não conseguem comparar facilmente proveniência/células | Medir uma tabela ou colunas normalizadas por fonte/execução e definir resolução/modelo disponível sem atribuições inventadas |
| Média | Commits separados entre Bruta e Tratada | Uma execução pode terminar com dados de etapas distintas persistidos | Definir estados de transformação e replay auditável; manter Bruta mesmo em erro e provar retomada com a mesma UUID |
| Média | Coleta disparada em POST síncrono, sem scheduler ou controle de concorrência | Interface pode aguardar requisições longas; chamadas simultâneas podem competir | Antes de scheduler, definir limite de concorrência e estado/progresso; avaliar ferramenta nova somente dentro do roadmap e com justificativa |
| Média | Documentação de roadmap e alguns documentos tinham afirmações antigas | Pessoas podem interpretar capacidades e pendências de forma errada | Manter estado por tarefa coerente com código; registrar data/versão de auditoria e evitar alegar validação não executada |
| Baixa | Índices não foram avaliados com cargas e planos reais nesta revisão | Pode haver custo ou acesso lento ao crescer | Coletar consultas reais e `EXPLAIN` antes de acrescentar índices |

## Estado do roadmap que esta leitura sustenta

As tarefas 01–50 e 52 aparecem como concluídas no roadmap, com a tarefa 51 (validação prática do Score) pendente. Os arquivos Docker e a aplicação local já existem, mas o roadmap agrupa as tarefas 53–59 e 60–65 e ainda as marca todas como pendentes. Isso é um status agregado grosseiro: os arquivos não provam que cada tarefa de automação/monitoramento ou cada requisito visual esteja concluído. Atualizar esse quadro exige decompor os grupos ou registrar claramente o que foi implementado e o que falta; esta auditoria não declara as etapas 08/09 completas.

## Evidências para revisão do código

| Afirmação | Arquivo para conferir |
|---|---|
| Uma UUID e parâmetros por ponto/fonte são montados no início da rodada | `codigo/coleta/executar_pipeline.py`, `codigo/coleta/identificador_execucao.py`, `codigo/coleta/metadados_execucao.py` |
| Respostas são persistidas antes da transformação | `codigo/coleta/executar_pipeline.py`, `codigo/coleta/persistencia_bruta.py`, `codigo/coleta/persistencia_meteorologica.py` |
| Clientes definem timeout e retentativas | `codigo/coleta/cliente_maritimo.py`, `codigo/coleta/cliente_meteorologico.py` |
| Campos de origem são mapeados para português e horas normalizadas | `codigo/transformacao/normalizador_maritimo.py`, `codigo/transformacao/normalizador_meteorologico.py`, `documentacao/fontes_de_dados.md` |
| Merge meteorológico usa chaves e valida cardinalidade | `codigo/transformacao/normalizador_meteorologico.py` |
| Grão e constraints são efetivados pelo banco | `banco/migracoes/001_definir_chaves_primarias_e_estrangeiras.sql`, `banco/migracoes/003_adicionar_restricoes_integridade.sql`, migrações 004/005 |
| Score, ranking, janelas e agregação diária são módulos separados | `codigo/analise/calculadora_surf_score.py`, `rankeador_praias.py`, `janelador_previsoes.py`, `agregador_diario_surfe.py` |
| Interface escolhe uma execução e calcula análises na leitura | `codigo/aplicacao/servidor_local.py` |
| Banco e aplicação ficam em rede local no Compose | `docker-compose.yml`, `Dockerfile` |

## Conclusão

O desenho tem boas invariantes de dados para um protótipo: histórico por rodada, payload de origem preservado, grão protegido e transformação sem imputação silenciosa. O maior ganho de maturidade virá de evidência operacional repetível: migração segura de schema, registros completos de falhas, cobertura automatizada, proveniência efetiva consultável e validação local do Score. A camada Analítica deve continuar explicitamente descrita como cálculo em memória até existir persistência versionada.
