# Roadmap

As fases seguem a ordem de dependência do SurfScore. As Fases 01 e 02 estão concluídas e validadas.

## Fase 01 — Planejamento e estrutura

- [x] Tarefa 01 — Criar o repositório SurfScore no GitHub (`gdracojj/surfscore`, privado).
- [x] Tarefa 02 — Criar a estrutura local de diretórios em português.
- [x] Tarefa 03 — Criar `README.md`.
- [x] Tarefa 04 — Documentar as camadas de dados.
- [x] Tarefa 05 — Documentar fontes e variáveis.
- [x] Tarefa 06 — Definir padrões de idioma, nomenclatura e organização.

## Fase 02 — Cadastro geográfico

- [x] Tarefa 07 — Pesquisar coordenadas das oito praias em estações oficiais de amostragem do INEA.
- [x] Tarefa 08 — Validar as oito coordenadas com `cell_selection=sea`; registrar as células retornadas. Prainha e Grumari compartilham uma célula de modelo.
- [x] Tarefa 09 — Pesquisar e registrar orientações S/SE; Prainha definida como S conforme decisão do usuário.
- [x] Tarefa 10 — Criar `configuracao/pontos.json` com proveniência.
- [x] Tarefa 11 — Validar estrutura, IDs e coordenadas do cadastro.

## Fase 03 — Modelagem do banco MySQL

- [x] Tarefa 12 — Definir a criação idempotente do banco MySQL `surfscore`.
- [x] Tarefa 13 — Criar a tabela `tratado_dimensao_ponto` para cadastrar as praias monitoradas.
- [x] Tarefa 14 — Criar a tabela `bruto_execucao_coleta` para controlar cada rodada do pipeline e registrar o estado geral e por fonte.
- [x] Tarefa 15 — Criar a tabela `bruto_resposta_maritima` para preservar as respostas da API Marinha.
- [x] Tarefa 16 — Criar `tratado_previsao_maritima` com medidas marinhas e colunas meteorológicas anuláveis.
- [x] Tarefa 17 — Definir chaves primárias e estrangeiras e garantir o grão único das previsões.
- [x] Tarefa 18 — Criar índices temporais para acompanhar execuções e consultar previsões e respostas por horário.
- [x] Tarefa 19 — Implementar restrições de integridade para coordenadas, HTTP, cronologia e medidas não negativas.
- [x] Tarefa 20 — Documentar tabelas, colunas, relações, índices e restrições do modelo relacional.

## Fase 04 — Coleta

- [x] Tarefa 21 — Criar o ambiente virtual Python local.
- [x] Tarefa 22 — Fixar as dependências HTTP, tabulares e de conexão ao MySQL.
- [x] Tarefa 23 — Implementar cliente HTTP para a API Marinha.
- [x] Tarefa 24 — Ler os pontos ativos do arquivo `configuracao/pontos.json`.
- [x] Tarefa 25 — Consultar a API Marinha para cada ponto ativo e associar cada resposta ao ponto.
- [x] Tarefa 26 — Tratar falhas de rede e HTTP por ponto, preservando respostas HTTP de erro.
- [x] Tarefa 27 — Configurar timeout e novas tentativas com espera exponencial.
- [x] Tarefa 28 — Gerar uma UUID única por rodada do pipeline.
- [x] Tarefa 29 — Montar e finalizar metadados da rodada, com estados por fonte.
- [x] Tarefa 30 — Persistir execução e respostas na camada Bruta sem duplicar tentativas ao reprocessar a mesma UUID.

## Fase 05 — Camada Tratada

- [x] Tarefa 31 — Ler respostas HTTP bem-sucedidas da camada Bruta e desserializar seus JSONs.
- [x] Tarefa 32 — Alinhar séries horárias em uma linha por timestamp usando Pandas.
- [x] Tarefa 33 — Mapear variáveis principais para colunas portuguesas e agrupar variáveis extras em JSON.
- [x] Tarefa 34 — Padronizar timestamps em UTC e solicitar unidades métricas à API Marinha.
- [x] Tarefa 35 — Preservar variáveis horárias ausentes como nulos, sem imputação.
- [x] Tarefa 36 — Validar timestamps, tipos numéricos e limites físicos gerais, retornando inconsistências sem alterar os valores.
- [x] Tarefa 37 — Impedir duplicidades no grão da previsão e rejeitar conflitos.
- [x] Tarefa 38 — Persistir previsões Tratadas com SQL parametrizado e comportamento idempotente.
- [x] Tarefa 39 — Relatar ausências e inconsistências da camada Tratada sem aplicar limiares não aprovados.

## Fase 06 — Integração meteorológica

- [x] Tarefa 40 — Criar `bruto_resposta_meteorologica` com chaves, status, índice temporal e idempotência por tentativa.
- [x] Tarefa 41 — Implementar cliente da API Meteorológica com parâmetros horários, unidades métricas e timeout/repetições.
- [x] Tarefa 42 — Coletar respostas meteorológicas por ponto e preservá-las na camada Bruta com idempotência.
- [x] Tarefa 43 — Alinhar variáveis meteorológicas e marinhas por praia, execução e horário previsto.
- [x] Tarefa 44 — Validar unidades, variáveis e arrays horários, coordenadas efetivas e proveniência meteorológica.

## Fase 07 — Camada Analítica e Surf Score

- [x] Tarefa 45 — Propor composição da nota 0–10 com força geral das ondas, ondulação e vento; registrar pesos e limites candidatos.
- [x] Tarefa 46 — Aprovar pesos, limites, perfil e tratamento de ausências para a nota 0–10.
- [x] Tarefa 47 — Implementar cálculo da nota aprovada de 0 a 10 por praia e horário previsto.
- [x] Tarefa 48 — Ranquear praias por execução e horário, preservando empates e notas ausentes.
- [x] Tarefa 49 — Gerar janelas contíguas com onda prevista e notas resumidas por praia e execução.
- [x] Tarefa 50 — Agregar cobertura e notas por praia, execução e dia UTC, sem classificação extra.
- [ ] Tarefa 51 — Validar a nota com observações locais e conhecimento prático por praia.
- [x] Tarefa 52 — Documentar limitações conhecidas e critérios para evolução da nota.

## Fase 08 — Automação

- [ ] Tarefas 53–59 — Criar arquivos Docker, automatizar execução, avaliar Airflow e implementar monitoramento e registros estruturados.

## Fase 09 — Visualização

- [ ] Tarefas 60–65 — Criar painel com condições, classificação de praias, séries de ondulação, comparação, histórico e mapa.

## Fase 10 — Qualidade e evolução

- [ ] Tarefas 66–73 — Implementar testes automatizados, completar documentação, avaliar confiabilidade, planejar expansão geográfica e estudar evolução estatística do Surf Score.
