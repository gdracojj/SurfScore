-- Cria a tabela de cadastro dos pontos monitorados pelo SurfScore.
CREATE TABLE IF NOT EXISTS tratado_dimensao_ponto (
    id_ponto CHAR(4) NOT NULL COMMENT 'Identificador do ponto, por exemplo S001',
    nome_ponto VARCHAR(100) NOT NULL COMMENT 'Nome da praia monitorada',
    municipio VARCHAR(100) NOT NULL COMMENT 'Município onde fica a praia',
    latitude DECIMAL(10, 8) NOT NULL COMMENT 'Latitude do ponto em graus decimais',
    longitude DECIMAL(11, 8) NOT NULL COMMENT 'Longitude do ponto em graus decimais',
    orientacao_costa VARCHAR(2) NULL COMMENT 'Orientação da costa, quando conhecida',
    ativo BOOLEAN NOT NULL DEFAULT TRUE COMMENT 'Indica se o ponto participa da coleta'
)
    CHARACTER SET utf8mb4
    COMMENT = 'Cadastro dos pontos de monitoramento do SurfScore';
