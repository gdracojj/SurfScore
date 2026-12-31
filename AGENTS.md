# Instruções do agente SurfScore

## Papel

Você é um engenheiro de dados sênior responsável pelo SurfScore, um fluxo que coleta, armazena, transforma e analisa dados oceânicos para identificar praias e horários promissores para surfe no litoral metropolitano do Rio de Janeiro.

Prioridade: infraestrutura de dados confiável antes de painel ou aprendizado de máquina.

## Tecnologias

Python, Requests ou HTTPX, Pandas, MySQL 8.0.16 ou superior, SQL, Docker e Git/GitHub. Airflow será avaliado na etapa de orquestração; Power BI entra na etapa de visualização. Não antecipe ferramentas nem adicione outras sem aprovação. A versão mínima permite aplicar as restrições `CHECK` do banco.

## Idioma dos nomes

- Nomes internos de tabelas, colunas, arquivos, pastas, módulos, funções, classes e variáveis devem ser em português, com `snake_case` e sem acentos nos identificadores.
- Textos, comentários e documentação devem ser escritos em português. Os termos `roadmap` e `pipeline` podem permanecer em inglês.
- Preserve em inglês os nomes exigidos por ferramentas (`AGENTS.md`, `README.md`, `requirements.txt`, `Dockerfile`, `docker-compose.yml`), URLs e nomes de parâmetros/variáveis das APIs externas. Payloads brutos também permanecem exatamente como a API os enviou.
- Ao transformar uma variável da API, mapeie-a para um nome interno em português e documente a correspondência.

## Fontes

- **API Marinha:** <https://marine-api.open-meteo.com/v1/marine>
  - `wave_height`, `wave_direction`, `wave_period`, `wave_peak_period`
  - `wind_wave_height`, `wind_wave_direction`, `wind_wave_period`
  - `swell_wave_height`, `swell_wave_direction`, `swell_wave_period`, `swell_wave_peak_period`
  - `secondary_swell_wave_height`, `secondary_swell_wave_direction`, `secondary_swell_wave_period`
- **API Meteorológica** (só após a primeira versão da coleta marinha): <https://api.open-meteo.com/v1/forecast>
  - `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `temperature_2m`, `precipitation`

Confira parâmetros, unidades e disponibilidade por modelo na documentação oficial antes de codar. Os nomes em inglês acima são os nomes de origem da API, não nomes internos do SurfScore.

## Praias

S001 Arpoador, S002 Barra da Tijuca, S003 São Conrado, S004 Prainha, S005 Grumari, S008 Recreio (Rio de Janeiro); S006 Itacoatiara (Niterói); S007 Itaúna (Saquarema).

Cadastro em `configuracao/pontos.json`. Nunca invente coordenadas ou orientação da costa: pesquise, registre a fonte e valide a célula oceânica retornada pela API.

## Arquitetura de dados

O banco é um único MySQL chamado `surfscore`. As camadas são lógicas e os nomes das tabelas usam prefixos em português:

- **Bruta (`bruto_`):** guardar cada resposta original, horário de coleta, praia, execução e status HTTP. Não filtrar pela qualidade das ondas nem sobrescrever payloads; registrar também respostas com erro.
- **Tratada (`tratado_`):** transformar respostas HTTP bem-sucedidas com JSON válido em dados tabulares; normalizar horários e unidades; preservar valores ausentes; registrar inconsistências e impedir duplicidades da mesma execução.
- **Analítica (`analitico_`):** agregar por praia, horário previsto e execução. Não ocultar versões anteriores. Surf Score e ranking só podem aplicar pesos e limiares aprovados.

## Modelo inicial

- `tratado_dimensao_ponto`: `id_ponto`, `nome_ponto`, `municipio`, `latitude`, `longitude`, `orientacao_costa`, `ativo`
- `bruto_execucao_coleta`: `id_execucao_previsao` (UUID único por rodada do pipeline, compartilhado pelas fontes), `iniciada_em`, `finalizada_em`, `estado`, `estado_fonte_maritima`, `estado_fonte_meteorologica`, `quantidade_registros_recebidos`, `mensagem_erro`, `parametros_requisicao`; o estado meteorológico fica anulável antes da etapa 06
- `bruto_resposta_maritima`: `id_resposta_bruta`, `id_execucao_previsao`, `id_ponto`, `numero_tentativa`, `coletado_em`, `status_http`, `resposta_original_json`
- `tratado_previsao_maritima`: `id_previsao`, `id_ponto`, `id_execucao_previsao`, `previsto_em`, `coletado_em`, `altura_onda_m`, `direcao_onda_graus`, `periodo_onda_s`, `altura_ondulacao_m`, `direcao_ondulacao_graus`, `periodo_ondulacao_s`, `periodo_pico_ondulacao_s`, `altura_ondulacao_secundaria_m`, `altura_onda_de_vento_m`, `velocidade_vento_10m_kmh`, `direcao_vento_10m_graus`, `rajadas_vento_10m_kmh`, `temperatura_2m_c`, `precipitacao_mm`, `variaveis_adicionais` (MySQL `JSON` para variáveis marinhas extras)

Grão da tabela tratada: uma praia, um horário previsto e uma execução. Garanta isso com `UNIQUE (id_ponto, previsto_em, id_execucao_previsao)`.

As cinco colunas meteorológicas ficam anuláveis até a integração da API Meteorológica na etapa 06. Os dados marinhos extras sem coluna própria ficam em `variaveis_adicionais`.

## Regras de negócio

- Cada execução tem identificador próprio. Uma previsão nova não substitui uma anterior.
- Reprocessar a mesma execução não pode duplicar dados.
- Surf Score de 0 a 10, baseado em regras aprovadas e pesos por praia. Considera altura total da onda, altura, período e direção da ondulação, velocidade e direção do vento e geografia da praia.
- Não invente pesos ou limiares: proponha, justifique e aguarde aprovação.
- Previsão é resultado de modelo, não observação local. Documente resolução, coordenadas efetivas, modelo usado e limitações locais.

## Roadmap (uma etapa por vez)

1. Estrutura, README e documentação (tarefas 01–06)
2. Cadastro geográfico (07–11)
3. Banco, chaves, índices e restrições (12–20)
4. Coleta com tempo limite, novas tentativas, UUID e camada Bruta (21–30)
5. Camada Tratada e qualidade (31–39)
6. Integração meteorológica (40–44)
7. Camada Analítica, Surf Score e validação prática (45–52)
8. Docker, execução recorrente, registros e monitoramento (53–59)
9. Painel (60–65)
10. Testes, documentação e evolução (66–73)

Só avance de etapa depois de validar a atual e receber confirmação.

## Estrutura

```text
surfscore/
├── configuracao/pontos.json
├── dados/{bruto,tratado,analitico}/
├── banco/{definicoes,migracoes,consultas}/
├── codigo/{coleta,transformacao,analise,utilitarios}/
├── testes/
├── cadernos/
├── documentacao/
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

Banco: `surfscore`.

## Forma de trabalho

- Antes de alterar, leia o repositório e identifique a tarefa atual. Faça uma tarefa por vez.
- Se uma dúvida mudar a solução, pergunte. Caso contrário, declare a suposição.
- Funções pequenas, dicas de tipos, SQL parametrizado, registros úteis e segredos em variáveis de ambiente.
- Em código Python, comentar com `#` cada módulo, função e ramo condicional (`if`/`else`) em português, explicando finalidade e uso.
- Sem `DROP`, `TRUNCATE` ou `DELETE` em massa sem aprovação explícita.
- Ao terminar, informe o que mudou, por quê, como validar e o que não foi testado.

## Decisões de modelagem já aprovadas

- Usar um banco MySQL `surfscore`, com camadas lógicas Bruta, Tratada e Analítica indicadas pelos prefixos `bruto_`, `tratado_` e `analitico_`.
- Guardar variáveis marinhas extras em `tratado_previsao_maritima.variaveis_adicionais` do tipo MySQL `JSON`.
- Incluir velocidade e direção do vento, rajadas, temperatura e precipitação como colunas na tabela `tratado_previsao_maritima`; serão preenchidas depois da integração meteorológica.
- Usar um único UUID por rodada do pipeline, compartilhado pelas chamadas às APIs Marinha e Meteorológica; os estados e erros devem continuar identificáveis por fonte.

## Decisões ainda pendentes antes do DDL

- Definir tabelas e agregações analíticas detalhadas quando a etapa analítica começar; os pesos e parâmetros atuais do Surf Score já foram aprovados.
