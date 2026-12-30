-- Cria a tabela Bruta que preserva cada resposta da API Marinha.
CREATE TABLE IF NOT EXISTS bruto_resposta_maritima (
    id_resposta_bruta BIGINT UNSIGNED NOT NULL COMMENT 'Identificador interno da resposta recebida',
    id_execucao_previsao CHAR(36) NOT NULL COMMENT 'UUID da rodada do pipeline',
    id_ponto CHAR(4) NOT NULL COMMENT 'Identificador da praia monitorada',
    coletado_em DATETIME(3) NOT NULL COMMENT 'Instante de recebimento em UTC',
    status_http SMALLINT UNSIGNED NOT NULL COMMENT 'Código HTTP retornado pela API',
    resposta_original_json JSON NOT NULL COMMENT 'Resposta original da API Marinha em formato JSON'
)
    CHARACTER SET utf8mb4
    COMMENT = 'Respostas originais da API Marinha por ponto e rodada';
