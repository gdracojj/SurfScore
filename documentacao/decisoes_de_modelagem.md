# Decisões de modelagem

O esquema físico aprovado está descrito no [modelo relacional](modelo_relacional.md).

## Decisões aprovadas

- Um único banco MySQL chamado `surfscore`.
- Camadas lógicas identificadas por prefixos em português: `bruto_`, `tratado_` e `analitico_`.
- Variáveis marinhas sem coluna tipada própria na coluna `variaveis_adicionais` do tipo MySQL `JSON` em `tratado_previsao_maritima`.
- Variáveis meteorológicas em colunas tipadas na mesma tabela tratada: `velocidade_vento_10m_kmh`, `direcao_vento_10m_graus`, `rajadas_vento_10m_kmh`, `temperatura_2m_c` e `precipitacao_mm`.
- Colunas meteorológicas são anuláveis para representar ausência de resposta ou de horário correspondente; a API Meteorológica já está integrada.
- Uma UUID por rodada do pipeline, compartilhada pelas chamadas às APIs Marinha e Meteorológica; o estado e os erros de cada fonte precisam ser registrados separadamente.
- MySQL 8.0.16 ou superior para garantir que as restrições `CHECK` sejam aplicadas pelo banco.
- Nomes internos em português, `snake_case` e sem acentos. Nomes de variáveis e payloads originais das APIs ficam em inglês para preservar compatibilidade e proveniência.
- Surf Score final na escala de 0 a 10: 0 representa mar flat sem onda e 10 representa condição ideal de surfe segundo limites aprovados. A nota combina força geral das ondas, ondulação e vento.
- Pesos aprovados do Surf Score: 25 para altura total da onda; 15 cada para altura, período e direção da ondulação; 15 cada para velocidade e direção do vento. Perfil intermediário, faixas e regra de ausência estão em [proposta_surf_score.md](proposta_surf_score.md).

## Por que usar JSON para variáveis marinhas extras

O JSON acomoda variáveis novas, específicas de alguns modelos ou ausentes em alguns horários sem exigir uma coluna relacional nova para cada campo esparso. O tipo JSON nativo do MySQL valida o documento ao gravá-lo e oferece funções para consultar seus valores.

O JSON é menos conveniente que colunas tipadas para filtros frequentes, agregações e validação de unidade. O MySQL não indexa diretamente uma coluna JSON; se um campo virar central para consultas, ele poderá ganhar uma coluna tipada própria ou uma coluna gerada com índice. As medidas principais continuam em colunas tipadas; o JSON fica reservado aos componentes adicionais.

## Nomes e colunas planejados

- `tratado_dimensao_ponto`: `id_ponto`, `nome_ponto`, `municipio`, `latitude`, `longitude`, `orientacao_costa`, `ativo`.
- `bruto_execucao_coleta`: `id_execucao_previsao` (UUID textual da rodada), `iniciada_em`, `finalizada_em`, `estado`, `estado_fonte_maritima`, `estado_fonte_meteorologica`, `quantidade_registros_recebidos`, `mensagem_erro` e `parametros_requisicao` em JSON. O estado meteorológico aceita `NULL` até a integração dessa fonte.
- `bruto_resposta_maritima`: `id_resposta_bruta`, `id_execucao_previsao`, `id_ponto`, `numero_tentativa`, `coletado_em`, `status_http`, `resposta_original_json`; unicidade por `(id_execucao_previsao, id_ponto, numero_tentativa)` para reprocessamento idempotente.
- `tratado_previsao_maritima`: identificadores e horários; medidas de onda e ondulação; cinco colunas meteorológicas acima; e `variaveis_adicionais` JSON.

Grão de `tratado_previsao_maritima`: uma praia, um horário previsto e uma execução de coleta. Restrição: `UNIQUE (id_ponto, previsto_em, id_execucao_previsao)`.

## Filtragem prevista por camada

### Bruta (`bruto_`, equivalente à camada Bronze)

- Na coleta, consultar apenas pontos com `ativo = true`.
- Guardar toda resposta original e seu `status_http`, inclusive falhas; não filtrar por altura, período, direção da ondulação ou vento.
- Preservar cada execução como histórico imutável.

### Tratada (`tratado_`, equivalente à camada Silver)

- Transformar respostas HTTP bem-sucedidas cujo corpo seja JSON estruturalmente válido. Falhas continuam disponíveis na camada Bruta e nos metadados da execução.
- Expandir séries horárias alinhando valores por `previsto_em`, padronizar horários em UTC e validar tipos e unidades.
- Manter ausências como `NULL` e registrar inconsistências. Não descartar um horário por falta de variável secundária nem aplicar limites de surfe que ainda não foram aprovados.
- Impedir duplicidade por `(id_ponto, previsto_em, id_execucao_previsao)` sem apagar versões anteriores.
- Alinhar as variáveis meteorológicas à mesma praia e ao mesmo horário previsto; deixar `NULL` quando a integração meteorológica ainda não tiver sido executada ou não retornar aquele horário.

### Analítica (`analitico_`, equivalente à camada Gold)

- Agregar por praia, horário e execução para preservar versões de previsão. Agregações diárias e semanais também mantêm o identificador da execução, salvo quando uma consulta declara explicitamente outra seleção.
- Filtros de praia e intervalo de datas são parâmetros de consulta, não exclusões permanentes.
- O Surf Score aprovado usa escala 0–10, pesos, faixas e regra de ausência descritos em `proposta_surf_score.md`; a aprovação não substitui validação prática.
- Uma consulta de condição atual deve identificar explicitamente a execução selecionada; o histórico completo continua disponível.

## Estado e pendências

- A API meteorológica e suas colunas tratadas já estão implementadas; a nulidade representa dados indisponíveis, não uma etapa ainda não iniciada.
- Pesos, faixas e regra de ausência do Surf Score foram aprovados e estão implementados nos módulos de análise.
- A validação prática do Surf Score com observações locais continua pendente.
- O desenho de tabelas analíticas detalhadas deve ser decidido quando a camada Analítica persistida for implementada. Atualmente, score, ranking, janelas e agregações são calculados em memória; não há tabela `analitico_`.
