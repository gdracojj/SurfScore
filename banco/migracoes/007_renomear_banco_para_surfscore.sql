-- Migra uma instalação existente do banco waveview para surfscore sem remover dados.
-- Execute uma única vez como usuário administrativo, com os serviços parados.
CREATE DATABASE IF NOT EXISTS surfscore
    CHARACTER SET utf8mb4;

RENAME TABLE
    waveview.tratado_dimensao_ponto TO surfscore.tratado_dimensao_ponto,
    waveview.bruto_execucao_coleta TO surfscore.bruto_execucao_coleta,
    waveview.bruto_resposta_maritima TO surfscore.bruto_resposta_maritima,
    waveview.tratado_previsao_maritima TO surfscore.tratado_previsao_maritima,
    waveview.bruto_resposta_meteorologica TO surfscore.bruto_resposta_meteorologica;

RENAME USER 'waveview_app'@'%' TO 'surfscore_app'@'%';
REVOKE ALL PRIVILEGES ON waveview.* FROM 'surfscore_app'@'%';
GRANT SELECT, INSERT, UPDATE ON surfscore.* TO 'surfscore_app'@'%';
FLUSH PRIVILEGES;
