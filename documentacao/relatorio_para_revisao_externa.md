# Dossiê técnico para revisão externa do SurfScore

## Instrução para a LLM revisora

Atue como recrutador técnico e engenheiro de dados sênior. Avalie o projeto como evidência de decisões de arquitetura e domínio do sistema de ponta a ponta. Não trate este dossiê como prova suficiente: confira as fontes citadas. Para cada conclusão sua, inclua caminho, linha, trecho curto e classificação `comprovado`, `inferido` ou `não verificável`. Não use elogios genéricos. Separe qualidade do desenho, qualidade da implementação, maturidade operacional e comunicação técnica. Priorize recomendações por impacto, esforço e risco; indique quais melhorias fortaleceriam uma entrevista ou portfólio.

## Identidade da versão auditada

- Repositório: `gdracojj/surfscore` (privado).
- Branch com a implementação completa observada: `seguranca-minimo-privilegio-mysql`.
- Commit remoto auditado: `a28d92584a014284528990700ea2737ce8977d30`, merge do PR #50 em 2026-12-30 20:49:26 UTC: [commit](https://github.com/gdracojj/surfscore/commit/a28d92584a014284528990700ea2737ce8977d30), [PR #50](https://github.com/gdracojj/surfscore/pull/50).
- A branch padrão é `main`, mas ela não contém essa linha completa de trabalho: a comparação do GitHub entre `main` e `task-46-aplicacao-web-local` retornou `diverged`, `ahead_by=139`, `behind_by=1`. A implementação foi trabalhada e o PR #50 foi integrado à branch de trabalho acima. Avalie o commit citado, não presuma que um clone da branch padrão `main` contenha as mesmas funcionalidades.
- O workspace usado para executar as coletas não tinha `HEAD` local (`git rev-parse HEAD` retornou `fatal: ambiguous argument 'HEAD'`) e listava os arquivos como não rastreados. Por isso o hash acima vem do GitHub; a árvore abaixo é a árvore de arquivos observada no workspace e deve ser comparada com o commit remoto antes de atribuir cada caminho ao commit.
- A API GitHub disponível para esta auditoria expôs o SHA do commit, mas não o SHA do objeto tree. Não invente um tree SHA.

## Árvore observada antes de incluir este dossiê

```text
.dockerignore
.env.example
.gitignore
AGENTS.md
Dockerfile
README.md
requirements.txt
docker-compose.yml
banco/definicoes/001_criar_banco.sql
banco/definicoes/002_criar_tabela_dimensao_ponto.sql
banco/definicoes/003_criar_tabela_execucao_coleta.sql
banco/definicoes/004_criar_tabela_resposta_maritima.sql
banco/definicoes/005_criar_tabela_previsao_maritima.sql
banco/definicoes/006_criar_tabela_resposta_meteorologica.sql
banco/definicoes/007_cadastrar_pontos.sql
banco/migracoes/001_definir_chaves_primarias_e_estrangeiras.sql
banco/migracoes/002_criar_indices_temporais.sql
banco/migracoes/003_adicionar_restricoes_integridade.sql
banco/migracoes/004_idempotencia_respostas_brutas.sql
banco/migracoes/005_integridade_respostas_meteorologicas.sql
banco/migracoes/006_restringir_privilegios_aplicacao.sql
codigo/analise/agregador_diario_surfe.py
codigo/analise/calculadora_surf_score.py
codigo/analise/janelador_previsoes.py
codigo/analise/rankeador_praias.py
codigo/aplicacao/__init__.py
codigo/aplicacao/servidor_local.py
codigo/coleta/cliente_maritimo.py
codigo/coleta/cliente_meteorologico.py
codigo/coleta/coletor_maritimo.py
codigo/coleta/coletor_meteorologico.py
codigo/coleta/executar_pipeline.py
codigo/coleta/identificador_execucao.py
codigo/coleta/leitor_pontos.py
codigo/coleta/metadados_execucao.py
codigo/coleta/persistencia_bruta.py
codigo/coleta/persistencia_meteorologica.py
codigo/transformacao/leitor_bruto.py
codigo/transformacao/leitor_meteorologico_bruto.py
codigo/transformacao/normalizador_maritimo.py
codigo/transformacao/normalizador_meteorologico.py
codigo/transformacao/persistencia_tratada.py
codigo/transformacao/verificador_qualidade.py
codigo/utilitarios/conexao_mysql.py
configuracao/pontos.json
documentacao/arquitetura.md
documentacao/decisoes_de_modelagem.md
documentacao/fontes_de_dados.md
documentacao/limitacoes_e_evolucao.md
documentacao/modelo_relacional.md
documentacao/padroes_de_desenvolvimento.md
documentacao/proposta_surf_score.md
documentacao/roadmap.md
```

São 53 arquivos. Não foram encontrados arquivos em `testes/`, `cadernos/` ou `.github/workflows/` nessa árvore.

## Objetivo e arquitetura implementada

SurfScore coleta previsões de ondas/ondulação e meteorologia para oito praias do litoral do RJ, mantém versões por execução, normaliza as séries em UTC, alinha as fontes e apresenta condições e ranking localmente. As fontes são as APIs Marinha e Meteorológica da Open-Meteo.

```text
configuracao/pontos.json
   -> cliente/coletor Marinha -----\
   -> cliente/coletor Meteorologia --+-> bruto_execucao_coleta
                                     +-> bruto_resposta_maritima
                                     +-> bruto_resposta_meteorologica
                                             |
                                  leitores + normalizadores Pandas
                                             |
                     merge em id_ponto + id_execucao + previsto_em
                                             |
                             tratado_previsao_maritima
                                             |
                Surf Score / ranking em memória na leitura do painel
                                             |
                               aplicação HTTP local
```

Evidência do fluxo: `codigo/coleta/executar_pipeline.py:52-64` cria UUID, parâmetros por ponto e execução; `:68-81` chama as duas fontes e persiste Bruta; `:83-115` relê Bruta, normaliza, valida, alinha e persiste Tratada; `:124-133` marca falha e preserva respostas já obtidas. Exemplo: `persistir_execucao_e_respostas_brutas(...)` e `persistir_respostas_meteorologicas_brutas(...)` antes da transformação.

### Decisões de arquitetura sustentadas pelo código

- **Camadas lógicas num único MySQL:** Bruta para execução/respostas, Tratada para série horária; prefixos `bruto_`, `tratado_`, `analitico_`. DDL em `banco/definicoes/` e integridade em `banco/migracoes/`.
- **Histórico e grão explícito:** uma UUID por execução; a chave tratada é `(id_ponto, previsto_em, id_execucao_previsao)`. `banco/migracoes/001_definir_chaves_primarias_e_estrangeiras.sql:27-40` inclui a chave única e FKs.
- **Retentativa controlada:** os dois clientes usam timeout de conexão 5 s e leitura 30 s, até três tentativas, repetindo 429/5xx e falhas de requisição com espera exponencial limitada. Evidência: `codigo/coleta/cliente_maritimo.py:51-93`; versão meteorológica em `codigo/coleta/cliente_meteorologico.py:48-93`.
- **Preservação antes da transformação:** respostas HTTP e metadados são gravados em transação; rollback em exceção. `codigo/coleta/persistencia_bruta.py:71-93,95-146,148-156`. O persistidor tratado usa `executemany`, `commit` e rollback: `codigo/transformacao/persistencia_tratada.py:121-150`.
- **Dados externos preservados, nomes internos traduzidos:** `codigo/transformacao/normalizador_maritimo.py:10-21` mapeia, por exemplo, `wave_height` para `altura_onda_m`; campos marinhos sem coluna própria permanecem no JSON `variaveis_adicionais` (`:23-30,90-129`). Meteorologia é mapeada em `codigo/transformacao/normalizador_meteorologico.py:9-17`.
- **Junção pelo grão, não pela posição de arrays:** chaves `id_ponto`, UUID e timestamp UTC (`normalizador_meteorologico.py:28-29,86-122`); merge `left` com validação `one_to_one` preserva previsões marinhas e deixa ausências meteorológicas nulas.
- **Surf Score determinístico e explicável:** escala 0–10; pesos 25/15/15/15/15/15, com alturas, swell, período e vento. Evidência: `codigo/analise/calculadora_surf_score.py:10-18,146-213`. Ausência de qualquer entrada necessária ou orientação gera nota nula (`:150-159`); mar flat com altura total abaixo de 0,3 m gera zero (`:202-204`). Direções usam distância angular circular e orientação da costa (`:178-190`).
- **Ranking com empates e nulos:** posição densa por execução/horário, sem posição para nota nula; `codigo/analise/rankeador_praias.py:23-64`.
- **Deploy local reprodutível:** Docker Compose inicia MySQL e app, publica as portas apenas em loopback e espera o healthcheck do banco (`docker-compose.yml:2-18,19-50`). Docker usa Python 3.14 e requirements fixados (`Dockerfile:1-16`, `requirements.txt:1-8`).
- **Privilégio limitado:** migração revoga tudo e concede `SELECT, INSERT, UPDATE` a `surfscore_app`; `banco/migracoes/006_restringir_privilegios_aplicacao.sql:1-3`.

## Modelo relacional: DDL, constraints e índices

Tabelas existentes no DDL: `tratado_dimensao_ponto`, `bruto_execucao_coleta`, `bruto_resposta_maritima`, `tratado_previsao_maritima`, `bruto_resposta_meteorologica`. Evidência: arquivos `banco/definicoes/002` a `006`; a tabela tratada contém colunas marinhas, cinco meteorológicas anuláveis e `variaveis_adicionais JSON` em `005_criar_tabela_previsao_maritima.sql:2-25`.

Constraints documentadas no código SQL:

- PKs de ponto, execução, respostas e previsão; FKs para ponto/execução com `ON DELETE RESTRICT`; grão único da previsão: `banco/migracoes/001_definir_chaves_primarias_e_estrangeiras.sql:7-40`.
- Unicidade das respostas por `(id_execucao_previsao, id_ponto, numero_tentativa)`: migration `004:1-6` para marinha e `005:4-17` para meteorologia.
- CHECK de latitude/longitude, cronologia da execução, status HTTP marinho e medidas não negativas: `003_adicionar_restricoes_integridade.sql:1-32`.
- CHECK de status HTTP meteorológico e índice por `coletado_em`: `005_integridade_respostas_meteorologicas.sql:19-23`.
- Índices temporais explícitos para execução, resposta marinha e previsão: `002_criar_indices_temporais.sql:1-11`; meteorologia ganha índice próprio na migration 005.

Limitação de evolução: Docker executa SQLs de init somente em volume novo; `README.md:55` informa que mudanças posteriores não são reaplicadas. As migrations não têm tabela de versão/runner de migração no código observado. O reviewer deve avaliar estratégia de evolução de schema, sem sugerir apagar o volume como solução padrão.

## Praias, coordenadas efetivas e séries reais

O cadastro tem origem em estações do INEA, não em medições do pico: `configuracao/pontos.json:1-8`. A orientação da costa tem fonte e observação específica para Prainha (`:73-95`). A auditoria consultou a execução real `3227bb81-2734-42ac-b866-e79ad3d14a4d`, sucesso, em 2026-12-30, e comparou coordenadas pedidas no JSON com `latitude`/`longitude` efetivos nos payloads Brutos de ambas as APIs. Distância é haversine aproximada em metros entre a coordenada cadastrada e cada coordenada efetiva.

| ID / praia | Pedido lat, lon | Célula Marinha lat, lon; distância | Célula Meteorológica lat, lon; distância | Série marinha / meteorológica |
|---|---|---|---|---|
| S001 Arpoador | -22.989444, -43.191667 | -23.000000, -43.166656; 2.816 m | -23.022848, -43.166138; 4.541 m | 168 / 168, iguais |
| S002 Barra da Tijuca | -23.011692, -43.335150 | -23.083332, -43.333330; 7.968 m | -23.022848, -43.354218; 2.312 m | 168 / 168, iguais |
| S003 São Conrado | -23.000006, -43.257528 | -23.083332, -43.250000; 9.297 m | -23.022848, -43.260193; 2.555 m | 168 / 168, iguais |
| S004 Prainha | -23.041111, -43.505000 | -23.083332, -43.500000; 4.723 m | -23.093145, -43.493713; 5.900 m | 168 / 168, iguais |
| S005 Grumari | -23.049722, -43.530556 | -23.083332, -43.500000; 4.872 m | -23.093145, -43.493713; 6.125 m | 168 / 168, iguais |
| S006 Itacoatiara | -22.975833, -43.030556 | -23.083332, -43.000000; 12.356 m | -23.022848, -43.072083; 6.738 m | 168 / 168, iguais |
| S007 Itaúna | -22.936453, -42.485592 | -22.916664, -42.500000; 2.649 m | -22.952549, -42.463470; 2.887 m | 168 / 168, iguais |
| S008 Recreio | -23.012750, -43.379994 | -23.083332, -43.416656; 8.699 m | -23.022848, -43.354218; 2.867 m | 168 / 168, iguais |

Nas oito praias, as duas fontes retornaram 168 timestamps alinhados exatamente, de `2026-12-30T00:00` a `2027-01-05T23:00`; todos os arrays horários observados tinham comprimento consistente. Isso comprova o alinhamento temporal desta execução, não equivalência espacial entre os modelos. As coordenadas efetivas Marinha e Meteorologia diferem; S004/S005 também compartilham célula nas duas fontes. A validação meteorológica checa intervalo das coordenadas, não igualdade com a coordenada pedida: `normalizador_meteorologico.py:217-245`. Pergunta útil: como representar resolução/célula por fonte e quantificar o impacto espacial no ranking?

## Execução real, duração observada e contagens

Janela observada no banco local: 2026-12-30 18:56:00 UTC até 20:47:56 UTC (aprox. 1 h 52 min; isso não demonstra coleta contínua nem agendamento). Consulta executada:

```sql
SELECT COUNT(*), MIN(iniciada_em), MAX(iniciada_em),
       SUM(estado='sucesso'), SUM(estado='parcial'), SUM(estado='falha')
FROM bruto_execucao_coleta;
```

Saída real: `total_execucoes=5`, `sucesso=4`, `parcial=1`, `falha=0`; `bruto_resposta_maritima=40`, `bruto_resposta_meteorologica=32`, `tratado_previsao_maritima=6720` em 5 UUIDs. As quatro execuções completas duraram aproximadamente 18, 20, 21 e 30 s; a parcial, 10 s (diferença de segundos calculada no MySQL).

UUIDs observadas: `9d3cc6d2-f9f4-4122-b4d8-08b56151c89b`, `2bcea88b-5805-4acb-b645-51afd010dc54`, `66fba5a1-7088-4e83-8cb8-b3ed5d69852c`, `05caa8ee-7956-4189-8266-d0bc3732ff94` (falha simulada) e `3227bb81-2734-42ac-b866-e79ad3d14a4d` (recuperação). Cada rodada bem-sucedida observada teve 8 respostas HTTP por fonte e 1.344 linhas Tratadas (8 × 168). A reexecução da persistência Tratada com a mesma UUID, reconstruída da Bruta, retornou `novas_linhas_inseridas_no_replay=0` e manteve 1.344 linhas.

Na execução parcial `05caa8ee-7956-4189-8266-d0bc3732ff94`, a Marinha foi sucesso, a indisponibilidade meteorológica foi simulada com `requests.ConnectionError` para os oito pontos; o status foi `parcial`, Bruta marinha=8, Bruta meteorológica=0, Tratada=1.344 com `velocidade_vento_10m_kmh IS NULL` em 1.344 linhas. O painel exibiu estado parcial, Meteorologia `falha` e aviso de nota/dados indisponíveis. A execução de recuperação voltou a sucesso nas duas fontes.

Observação arquitetural verificável: o campo `quantidade_registros_recebidos` foi 16 nesta execução parcial, embora apenas 8 respostas HTTP tenham chegado e sido guardadas na Bruta. Em `executar_pipeline.py:75-78,117-120,124-129`, a quantidade é `len(respostas_marinhas)+len(respostas_meteorologicas)`, incluindo resultados de transporte sem resposta HTTP. Avaliar renomear para tentativas/resultados processados ou separar contagem de respostas HTTP e falhas de transporte.

## Testes, CI e validações que existem

- Não há arquivos de teste nem `.github/workflows/` na árvore observada. O roadmap ainda lista testes como pendência (`documentacao/roadmap.md:86-88`).
- No commit `a28d925...`, o status agregado consultado no GitHub retornou `statuses=[]`; a consulta de GitHub Actions para evento `push` retornou `workflow_runs=[]`. Portanto não há saída de CI para citar como aprovada.
- Validações manuais executadas nesta sessão: `python -m py_compile codigo/aplicacao/servidor_local.py codigo/coleta/executar_pipeline.py` (exit 0); `docker compose config --quiet` (exit 0); `docker compose up -d --build` concluiu; MySQL `healthy`; aplicação `running`; `GET /` e `POST /coletar` reais retornaram HTTP 200. Foram feitas quatro coletas completas reais e uma simulação parcial. Isso é verificação manual de integração local, não substitui testes automatizados ou CI.

## Lacunas e tensões para uma revisão crítica

1. **Branch de entrega:** `main` é default, mas está divergente da branch onde foi integrado o PR #50. Prioridade alta para release/portfólio: consolidar a stack em `main` ou documentar claramente qual branch representa a versão demonstrável.
2. **Testes e CI ausentes:** falta uma suíte para retries, mapeamento de unidade, séries desalinhadas, dados nulos, estados parciais, conflitos de grão e replays. A lógica de domínio existe, mas a regressão depende de operação manual.
3. **Camada Analítica não materializada:** há calculadora, ranker, janelador e agregador in-memory, porém não há tabela `analitico_` nem coluna/tabela persistida de score. A UI recalcula nota ao ler. Isso preserva dados fonte, mas deixa versão de pesos e score histórico sem snapshot reprodutível.
4. **Proveniência espacial:** coordenadas efetivas estão no JSON Bruto e são verificadas por faixa, mas não são persistidas como coordenadas/modelo normalizados por fonte/rodada. Células marinha/meteorologia diferem por até ~12,4 km de uma estação/ponto solicitado nesta coleta; o merge é por praia/UUID/hora, não por célula equivalente.
5. **Diagnóstico de falha de transporte:** `persistencia_bruta.py:120-124` pula respostas sem status HTTP; estados por fonte são guardados, mas mensagens por ponto ficam em logs, não em tabela. No cliente, `response.json()` ocorre antes de registrar status (`cliente_maritimo.py:71-79`); corpo de erro não JSON pode cair na exceção e perder status/corpo Bruto. Avaliar armazenamento de corpo textual e resultado de cada tentativa.
6. **Métrica da execução:** contagem de resultados inclui falhas sem HTTP, conforme a execução parcial real acima. Hoje o nome `quantidade_registros_recebidos` é ambíguo.
7. **Transação ponta a ponta:** persistência Bruta, Bruta meteorológica e Tratada usa transações separadas. Isso favorece preservação de respostas, mas a execução pode ficar parcialmente gravada se uma etapa seguinte falhar; estados finais tentam representar isso. Revisar invariantes e reprocessamento após falha entre commits.
8. **Migração de schema:** SQL é inicializado pelo entrypoint do MySQL em volume vazio; mudanças em bancos existentes não têm mecanismo automático de versão. Planejar caminho de upgrade seguro.
9. **Painel e operação:** coleta é acionada manualmente por POST síncrono, sem scheduler, lock contra duas coletas simultâneas, indicador de progresso ou monitoramento. A resposta GET não tem tratamento explícito para exceção de banco. O escopo é local; não apresentar como serviço de produção.
10. **Documentação drift:** `README.md:5` diz score 0–100; decisão aprovada e código dizem 0–10 (`decisoes_de_modelagem.md:15-16`, `calculadora_surf_score.py:32-33`). `AGENTS.md:61-62,115-117` ainda diz 0–100 e que pesos aguardam aprovação. `decisoes_de_modelagem.md:11,56-58` mantém meteorologia/pesos pendentes. `arquitetura.md:64-75` diz que resposta meteorológica ainda será criada embora já exista. `roadmap.md:78-84` marca Docker e painel não iniciados embora estejam implementados e rodando. Corrigir isso é importante para a credibilidade do projeto.

## Estado do produto em uma frase verificável

É um protótipo de engenharia de dados ponta a ponta que já coleta duas APIs reais, preserva versões em MySQL, transforma séries horárias, calcula ranking em execução e oferece painel local Dockerizado; ainda não é um pipeline operado continuamente nem uma plataforma com camada Gold persistida, testes automatizados e CI.

## Perguntas para responder na revisão

1. Quais decisões mostram domínio real de modelagem, qualidade, idempotência, retries e proveniência? Cite trecho exato para cada uma.
2. Quais decisões estão só documentadas, mas não efetivadas no sistema? Quais são as três lacunas mais importantes?
3. O grão, chaves, índices e FKs dão suporte aos principais acessos observados? Que índice ou chave adicional só seria justificável após medir consultas?
4. Avalie a preservação Bruta e as fronteiras transacionais. Como evitar perder status/corpo em erro não JSON e como permitir reprocessamento de forma auditável?
5. As coordenadas reais e as células efetivas são adequadas para comparar os oito picos? Como comunicar resolução e diferença entre fontes sem extrapolar precisão?
6. Como versionar e persistir score, parâmetros e proveniência analítica sem duplicar indevidamente o dado fonte?
7. Que conjunto mínimo de testes unitários, integração e CI demonstraria qualidade sem depender de chamadas reais às APIs em cada PR?
8. Se esta fosse entrevista para Data Engineer, que perguntas você faria para distinguir autoria/entendimento do sistema de simples implementação por tutorial? Que respostas do próprio projeto seriam evidência forte?
9. Dê uma sequência de evolução em etapas pequenas, com critério observável de pronto e sem sugerir ferramentas fora de Python, Requests, Pandas, MySQL e Docker sem justificar a necessidade.

## Mapa de afirmações e trechos citáveis

| Afirmação | Evidência | Trecho curto literal |
|---|---|---|
| Coordenadas vêm de estações de água e não são garantidamente o pico | `configuracao/pontos.json:3-5` | `"não representam necessariamente o pico de surfe."` |
| A célula marinha efetiva é registrada por ponto | `configuracao/pontos.json:22-28` | `"latitude_celula": -23.0, "longitude_celula": -43.166656` |
| O grão tratado impede duplicar uma praia/horário/execução | `banco/migracoes/001_definir_chaves_primarias_e_estrangeiras.sql:31-32` | `UNIQUE (id_ponto, previsto_em, id_execucao_previsao)` |
| A resposta bruta é idempotente por tentativa | `banco/migracoes/004_idempotencia_respostas_brutas.sql:5-6` | `UNIQUE (id_execucao_previsao, id_ponto, numero_tentativa)` |
| O banco rejeita cronologia inválida e medidas físicas negativas | `banco/migracoes/003_adicionar_restricoes_integridade.sql:8-11,18-32` | `CHECK (finalizada_em IS NULL OR finalizada_em >= iniciada_em)` |
| O app não recebe DDL nem permissão de exclusão | `banco/migracoes/006_restringir_privilegios_aplicacao.sql:1-3` | `GRANT SELECT, INSERT, UPDATE ON surfscore.* TO 'surfscore_app'@'%'` |
| Timeout e retries são explícitos | `codigo/coleta/cliente_maritimo.py:55-58,70-90` | `quantidade_tentativas: int = 3`; `timeout=(tempo_limite_conexao, tempo_limite_leitura)` |
| Bruta usa transação e rollback | `codigo/coleta/persistencia_bruta.py:145-151` | `conexao.commit()` / `conexao.rollback()` |
| Join alinha por chave e rejeita relação muitos-para-muitos | `codigo/transformacao/normalizador_meteorologico.py:102-110` | `how="left", validate="one_to_one"` |
| Score depende de seis campos e retorna nulo em falta | `codigo/analise/calculadora_surf_score.py:150-159` | `if any(valor is None ...): return None` |
| Score é escala 0–10, não 0–100 | `codigo/analise/calculadora_surf_score.py:32-33,206-213` | `COLUNA_NOTA_SURFE = "nota_surfe_0_10"`; `... / 100.0` |
| UI é publicada apenas no host local | `docker-compose.yml:13-18` | `127.0.0.1:${SURFSCORE_WEB_PORT:-8765}:8765` |
| Painel mostra estado por fonte em caso parcial | `codigo/aplicacao/servidor_local.py:115-127,174-185` | `Meteorologia: {estado_meteorologico}`; `Coleta parcial registrada.` |
| README diz 0–100, divergindo do cálculo | `README.md:5` versus `decisoes_de_modelagem.md:15-16` | README: `Surf Score, de 0 a 100`; decisão: `escala de 0 a 10` |
| A documentação do roadmap ainda marca Docker e painel pendentes | `documentacao/roadmap.md:78-88` | `Tarefas 53–59` e `Tarefas 60–65` aparecem com `[ ]` |

## Saídas operacionais preservadas para conferir

O workspace de auditoria observou estas saídas (UTC):

```text
python -m py_compile codigo/aplicacao/servidor_local.py codigo/coleta/executar_pipeline.py
exit 0

docker compose config --quiet
exit 0

docker compose ps
surfscore_aplicacao  Up  127.0.0.1:8765->8765/tcp
surfscore_mysql      Up (healthy)  127.0.0.1:3307->3306/tcp

POST http://127.0.0.1:8765/coletar
HTTP 200; resposta "Coleta concluída; os dados foram atualizados."
```

O código HTTP 200 e as contagens demonstram execução manual neste workspace, não disponibilidade histórica/contínua. As coletas foram feitas em 2026-12-30. Nenhuma chamada às APIs foi adicionada à suíte automatizada porque não há suíte/CI configurados.
