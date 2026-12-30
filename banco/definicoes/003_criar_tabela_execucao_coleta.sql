-- Cria a tabela de controle das rodadas do pipeline SurfScore.
CREATE TABLE IF NOT EXISTS bruto_execucao_coleta (
    id_execucao_previsao CHAR(36) NOT NULL COMMENT 'UUID textual único da rodada do pipeline',
    iniciada_em DATETIME(3) NOT NULL COMMENT 'Instante de início em UTC',
    finalizada_em DATETIME(3) NULL COMMENT 'Instante de término em UTC',
    estado VARCHAR(30) NOT NULL COMMENT 'Estado geral da rodada',
    estado_fonte_maritima VARCHAR(30) NOT NULL COMMENT 'Estado da chamada à API Marinha',
    estado_fonte_meteorologica VARCHAR(30) NULL COMMENT 'Estado da chamada meteorológica; nulo antes da integração',
    quantidade_registros_recebidos INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Quantidade total de registros recebidos',
    mensagem_erro TEXT NULL COMMENT 'Detalhe de erro geral, quando houver',
    parametros_requisicao JSON NOT NULL COMMENT 'Parâmetros agrupados por fonte da API'
)
    CHARACTER SET utf8mb4
    COMMENT = 'Controle de execução e estado das fontes do SurfScore';
