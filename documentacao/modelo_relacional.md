# Modelo relacional

## Banco e organização

O SurfScore usa um único banco MySQL, `surfscore`. As camadas são lógicas e usam prefixos nos nomes das tabelas: `bruto_` para respostas e execuções, `tratado_` para dados tabulares validados e `analitico_` para agregações futuras. O banco deve usar MySQL 8.0.16 ou superior para aplicar as restrições `CHECK`.

## Relações

```mermaid
erDiagram
    tratado_dimensao_ponto ||--o{ bruto_resposta_maritima : recebe
    tratado_dimensao_ponto ||--o{ bruto_resposta_meteorologica : recebe
    bruto_execucao_coleta ||--o{ bruto_resposta_maritima : agrupa
    bruto_execucao_coleta ||--o{ bruto_resposta_meteorologica : agrupa
    tratado_dimensao_ponto ||--o{ tratado_previsao_maritima : identifica
    bruto_execucao_coleta ||--o{ tratado_previsao_maritima : versiona

    tratado_dimensao_ponto {
        CHAR id_ponto PK
        VARCHAR nome_ponto
        VARCHAR municipio
        DECIMAL latitude
        DECIMAL longitude
        VARCHAR orientacao_costa
        BOOLEAN ativo
    }
    bruto_execucao_coleta {
        CHAR id_execucao_previsao PK
        DATETIME iniciada_em
        DATETIME finalizada_em
        VARCHAR estado
        VARCHAR estado_fonte_maritima
        VARCHAR estado_fonte_meteorologica
        INT quantidade_registros_recebidos
        TEXT mensagem_erro
        JSON parametros_requisicao
    }
    bruto_resposta_maritima {
        BIGINT id_resposta_bruta PK
        CHAR id_execucao_previsao FK
        CHAR id_ponto FK
        SMALLINT numero_tentativa
        DATETIME coletado_em
        SMALLINT status_http
        JSON resposta_original_json
    }
    bruto_resposta_meteorologica {
        BIGINT id_resposta_meteorologica PK
        CHAR id_execucao_previsao FK
        CHAR id_ponto FK
        SMALLINT numero_tentativa
        DATETIME coletado_em
        SMALLINT status_http
        JSON resposta_original_json
    }
    tratado_previsao_maritima {
        BIGINT id_previsao PK
        CHAR id_ponto FK
        CHAR id_execucao_previsao FK
        DATETIME previsto_em
        DATETIME coletado_em
        DECIMAL altura_onda_m
        DECIMAL direcao_onda_graus
        DECIMAL periodo_onda_s
        DECIMAL altura_ondulacao_m
        DECIMAL direcao_ondulacao_graus
        DECIMAL periodo_ondulacao_s
        DECIMAL periodo_pico_ondulacao_s
        DECIMAL altura_ondulacao_secundaria_m
        DECIMAL altura_onda_de_vento_m
        DECIMAL velocidade_vento_10m_kmh
        DECIMAL direcao_vento_10m_graus
        DECIMAL rajadas_vento_10m_kmh
        DECIMAL temperatura_2m_c
        DECIMAL precipitacao_mm
        JSON variaveis_adicionais
    }
```

## Definição das tabelas

### `tratado_dimensao_ponto`

| Coluna | Tipo | Nulo | Regra |
|---|---|---:|---|
| `id_ponto` | `CHAR(4)` | Não | Chave primária; identificador como S001 |
| `nome_ponto` | `VARCHAR(100)` | Não | Nome da praia |
| `municipio` | `VARCHAR(100)` | Não | Município |
| `latitude` | `DECIMAL(10,8)` | Não | Entre -90 e 90 |
| `longitude` | `DECIMAL(11,8)` | Não | Entre -180 e 180 |
| `orientacao_costa` | `VARCHAR(2)` | Sim | Orientação documentada; nula se não validada |
| `ativo` | `BOOLEAN` | Não | Padrão verdadeiro |

### `bruto_execucao_coleta`

| Coluna | Tipo | Nulo | Regra |
|---|---|---:|---|
| `id_execucao_previsao` | `CHAR(36)` | Não | Chave primária; uma UUID compartilhada por rodada do pipeline |
| `iniciada_em` | `DATETIME(3)` | Não | UTC |
| `finalizada_em` | `DATETIME(3)` | Sim | UTC; não pode anteceder o início |
| `estado` | `VARCHAR(30)` | Não | Estado geral, controlado pela aplicação |
| `estado_fonte_maritima` | `VARCHAR(30)` | Não | Estado da API Marinha |
| `estado_fonte_meteorologica` | `VARCHAR(30)` | Sim | Estado da API Meteorológica; pode ser nulo em execuções anteriores à integração ou enquanto ainda não definido |
| `quantidade_registros_recebidos` | `INT UNSIGNED` | Não | Padrão zero |
| `mensagem_erro` | `TEXT` | Sim | Erro geral, quando houver |
| `parametros_requisicao` | `JSON` | Não | Parâmetros agrupados por fonte |

### `bruto_resposta_maritima`

| Coluna | Tipo | Nulo | Regra |
|---|---|---:|---|
| `id_resposta_bruta` | `BIGINT UNSIGNED` | Não | Chave primária, incremento automático |
| `id_execucao_previsao` | `CHAR(36)` | Não | Chave estrangeira para `bruto_execucao_coleta` |
| `id_ponto` | `CHAR(4)` | Não | Chave estrangeira para `tratado_dimensao_ponto` |
| `numero_tentativa` | `SMALLINT UNSIGNED` | Não | Número da tentativa HTTP dentro da rodada |
| `coletado_em` | `DATETIME(3)` | Não | UTC |
| `status_http` | `SMALLINT UNSIGNED` | Não | Entre 100 e 599 |
| `resposta_original_json` | `JSON` | Não | Payload JSON original; corpo não JSON fica em envelope textual com tipo de conteúdo |

Restrição única: `(id_execucao_previsao, id_ponto, numero_tentativa)`. Reprocessar uma rodada não duplica nem substitui a resposta já gravada para aquela tentativa.

Falhas sem resposta HTTP são registradas no controle da execução. Respostas HTTP de erro permanecem na camada Bruta com o status e o JSON retornado.

### `bruto_resposta_meteorologica`

| Coluna | Tipo | Nulo | Regra |
|---|---|---:|---|
| `id_resposta_meteorologica` | `BIGINT UNSIGNED` | Não | Chave primária, incremento automático |
| `id_execucao_previsao` | `CHAR(36)` | Não | Chave estrangeira para `bruto_execucao_coleta` |
| `id_ponto` | `CHAR(4)` | Não | Chave estrangeira para `tratado_dimensao_ponto` |
| `numero_tentativa` | `SMALLINT UNSIGNED` | Não | Número da tentativa HTTP dentro da rodada |
| `coletado_em` | `DATETIME(3)` | Não | UTC |
| `status_http` | `SMALLINT UNSIGNED` | Não | Entre 100 e 599 |
| `resposta_original_json` | `JSON` | Não | Payload JSON original; corpo não JSON fica em envelope textual com tipo de conteúdo |

Restrição única: `(id_execucao_previsao, id_ponto, numero_tentativa)`. Reprocessar uma rodada não duplica nem substitui a resposta meteorológica gravada para aquela tentativa.

### `tratado_previsao_maritima`

| Coluna | Tipo | Nulo | Regra |
|---|---|---:|---|
| `id_previsao` | `BIGINT UNSIGNED` | Não | Chave primária, incremento automático |
| `id_ponto` | `CHAR(4)` | Não | Chave estrangeira para `tratado_dimensao_ponto` |
| `id_execucao_previsao` | `CHAR(36)` | Não | Chave estrangeira para `bruto_execucao_coleta` |
| `previsto_em` | `DATETIME(3)` | Não | UTC |
| `coletado_em` | `DATETIME(3)` | Não | UTC |
| `altura_onda_m` | `DECIMAL(8,3)` | Sim | Metros; não negativa |
| `direcao_onda_graus` | `DECIMAL(6,2)` | Sim | Graus |
| `periodo_onda_s` | `DECIMAL(8,3)` | Sim | Segundos; não negativo |
| `altura_ondulacao_m` | `DECIMAL(8,3)` | Sim | Metros; não negativa |
| `direcao_ondulacao_graus` | `DECIMAL(6,2)` | Sim | Graus |
| `periodo_ondulacao_s` | `DECIMAL(8,3)` | Sim | Segundos; não negativo |
| `periodo_pico_ondulacao_s` | `DECIMAL(8,3)` | Sim | Segundos; não negativo |
| `altura_ondulacao_secundaria_m` | `DECIMAL(8,3)` | Sim | Metros; não negativa |
| `altura_onda_de_vento_m` | `DECIMAL(8,3)` | Sim | Metros; não negativa |
| `velocidade_vento_10m_kmh` | `DECIMAL(8,3)` | Sim | km/h; não negativa |
| `direcao_vento_10m_graus` | `DECIMAL(6,2)` | Sim | Graus |
| `rajadas_vento_10m_kmh` | `DECIMAL(8,3)` | Sim | km/h; não negativa |
| `temperatura_2m_c` | `DECIMAL(6,2)` | Sim | Graus Celsius |
| `precipitacao_mm` | `DECIMAL(8,3)` | Sim | Acumulado horário em milímetros; não negativo |
| `variaveis_adicionais` | `JSON` | Sim | Componentes marinhos sem coluna própria, usando chaves originais da API |

As colunas meteorológicas ficam nulas até a integração da API Meteorológica. A restrição única `(id_ponto, previsto_em, id_execucao_previsao)` preserva versões de previsão de rodadas diferentes e impede duplicar o mesmo grão dentro de uma rodada.

## Relações, índices e integridade

- As tabelas usam InnoDB.
- As respostas marinhas e previsões tratadas referenciam o ponto e a rodada correspondentes.
- Cada resposta Bruta é identificada por UUID, ponto e número da tentativa; reprocessamentos não criam cópias nem alteram respostas históricas.
- Chaves estrangeiras usam `ON UPDATE RESTRICT` e `ON DELETE RESTRICT`, preservando o histórico.
- Índices secundários: `bruto_execucao_coleta(iniciada_em)`, `bruto_resposta_maritima(coletado_em)`, `bruto_resposta_meteorologica(coletado_em)` e `tratado_previsao_maritima(previsto_em)`. O MySQL também cria índices de suporte necessários às chaves estrangeiras.
- Restrições `CHECK`: latitude e longitude dentro dos intervalos geográficos, término nulo ou posterior ao início, status HTTP entre 100 e 599 e medidas físicas não negativas.
- As restrições físicas não definem qualidade de surfe nem limites do Surf Score.

## Integração meteorológica

O estado meteorológico da fonte fica em `bruto_execucao_coleta`. Respostas originais são persistidas em `bruto_resposta_meteorologica`, com o mesmo contrato de proveniência, tentativas, status HTTP e idempotência de `bruto_resposta_maritima`. As medidas meteorológicas são alinhadas ao ponto, horário previsto e UUID na tabela tratada; continuam anuláveis quando não estão disponíveis.

## Filtros por camada

- **Bruta:** selecionar pontos ativos para coleta, mas preservar respostas válidas e falhas sem filtro por qualidade. Não sobrescrever execuções anteriores.
- **Tratada:** expandir séries horárias válidas, converter horários e unidades, manter ausências como `NULL` e registrar inconsistências. Não descartar horários por falta de variáveis secundárias.
- **Analítica:** os módulos atuais calculam por ponto, horário e UUID em memória, mantendo versões de entrada históricas. Filtros de ponto e período são parâmetros. Pesos e limites aprovados estão documentados; validação prática continua pendente e não há tabela analítica persistida.
