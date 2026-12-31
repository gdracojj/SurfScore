-- Cria a tabela Tratada com uma linha por ponto, horário previsto e rodada.
CREATE TABLE IF NOT EXISTS tratado_previsao_maritima (
    id_previsao BIGINT UNSIGNED NOT NULL COMMENT 'Identificador interno da previsão',
    id_ponto CHAR(4) NOT NULL COMMENT 'Identificador da praia monitorada',
    id_execucao_previsao CHAR(36) NOT NULL COMMENT 'UUID da rodada do pipeline',
    previsto_em DATETIME(3) NOT NULL COMMENT 'Horário previsto em UTC',
    coletado_em DATETIME(3) NOT NULL COMMENT 'Horário da coleta marinha em UTC',
    altura_onda_m DECIMAL(8, 3) NULL COMMENT 'Altura das ondas em metros',
    direcao_onda_graus DECIMAL(6, 2) NULL COMMENT 'Direção das ondas em graus',
    periodo_onda_s DECIMAL(8, 3) NULL COMMENT 'Período das ondas em segundos',
    altura_ondulacao_m DECIMAL(8, 3) NULL COMMENT 'Altura do swell em metros',
    direcao_ondulacao_graus DECIMAL(6, 2) NULL COMMENT 'Direção do swell em graus',
    periodo_ondulacao_s DECIMAL(8, 3) NULL COMMENT 'Período do swell em segundos',
    periodo_pico_ondulacao_s DECIMAL(8, 3) NULL COMMENT 'Período de pico do swell em segundos',
    altura_ondulacao_secundaria_m DECIMAL(8, 3) NULL COMMENT 'Altura do swell secundário em metros',
    altura_onda_de_vento_m DECIMAL(8, 3) NULL COMMENT 'Altura das ondas geradas pelo vento em metros',
    velocidade_vento_10m_kmh DECIMAL(8, 3) NULL COMMENT 'Velocidade do vento a 10 metros em km/h',
    direcao_vento_10m_graus DECIMAL(6, 2) NULL COMMENT 'Direção do vento a 10 metros em graus',
    rajadas_vento_10m_kmh DECIMAL(8, 3) NULL COMMENT 'Rajadas de vento a 10 metros em km/h',
    temperatura_2m_c DECIMAL(6, 2) NULL COMMENT 'Temperatura a 2 metros em graus Celsius',
    precipitacao_mm DECIMAL(8, 3) NULL COMMENT 'Precipitação horária em milímetros',
    variaveis_adicionais JSON NULL COMMENT 'Variáveis marinhas adicionais com chaves originais da API'
)
    CHARACTER SET utf8mb4
    COMMENT = 'Previsões oceânicas e meteorológicas por ponto e rodada';
