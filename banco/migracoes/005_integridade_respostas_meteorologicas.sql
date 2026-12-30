-- Prepara a tabela Bruta meteorológica para relações e consultas temporais.
ALTER TABLE bruto_resposta_meteorologica ENGINE = InnoDB;

-- Define a identidade, proveniência e idempotência das tentativas meteorológicas.
ALTER TABLE bruto_resposta_meteorologica
    MODIFY id_resposta_meteorologica BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    ADD CONSTRAINT pk_bruto_resposta_meteorologica PRIMARY KEY (id_resposta_meteorologica),
    ADD CONSTRAINT fk_bruto_resposta_meteorologica_execucao
        FOREIGN KEY (id_execucao_previsao)
        REFERENCES bruto_execucao_coleta (id_execucao_previsao)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    ADD CONSTRAINT fk_bruto_resposta_meteorologica_ponto
        FOREIGN KEY (id_ponto)
        REFERENCES tratado_dimensao_ponto (id_ponto)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    ADD CONSTRAINT uq_bruto_resposta_meteorologica_execucao_ponto_tentativa
        UNIQUE (id_execucao_previsao, id_ponto, numero_tentativa);

-- Limita status HTTP e cria índice para consultar respostas meteorológicas no tempo.
ALTER TABLE bruto_resposta_meteorologica
    ADD CONSTRAINT ck_bruto_resposta_meteorologica_status_http
        CHECK (status_http BETWEEN 100 AND 599),
    ADD INDEX ix_bruto_resposta_meteorologica_coletado_em (coletado_em);
