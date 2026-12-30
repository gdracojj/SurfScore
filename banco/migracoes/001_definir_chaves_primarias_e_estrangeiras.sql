-- Garante um mecanismo compatível com chaves estrangeiras nas tabelas do modelo.
ALTER TABLE tratado_dimensao_ponto ENGINE = InnoDB;
ALTER TABLE bruto_execucao_coleta ENGINE = InnoDB;
ALTER TABLE bruto_resposta_maritima ENGINE = InnoDB;
ALTER TABLE tratado_previsao_maritima ENGINE = InnoDB;

-- Define as chaves primárias das dimensões e execuções.
ALTER TABLE tratado_dimensao_ponto
    ADD CONSTRAINT pk_tratado_dimensao_ponto PRIMARY KEY (id_ponto);

ALTER TABLE bruto_execucao_coleta
    ADD CONSTRAINT pk_bruto_execucao_coleta PRIMARY KEY (id_execucao_previsao);

-- Define identificadores automáticos e relações da camada Bruta.
ALTER TABLE bruto_resposta_maritima
    MODIFY id_resposta_bruta BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    ADD CONSTRAINT pk_bruto_resposta_maritima PRIMARY KEY (id_resposta_bruta),
    ADD CONSTRAINT fk_bruto_resposta_execucao
        FOREIGN KEY (id_execucao_previsao)
        REFERENCES bruto_execucao_coleta (id_execucao_previsao)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    ADD CONSTRAINT fk_bruto_resposta_ponto
        FOREIGN KEY (id_ponto)
        REFERENCES tratado_dimensao_ponto (id_ponto)
        ON UPDATE RESTRICT ON DELETE RESTRICT;

-- Define o identificador da fato, as relações e o grão aprovado.
ALTER TABLE tratado_previsao_maritima
    MODIFY id_previsao BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    ADD CONSTRAINT pk_tratado_previsao_maritima PRIMARY KEY (id_previsao),
    ADD CONSTRAINT uq_tratado_previsao_ponto_horario_execucao
        UNIQUE (id_ponto, previsto_em, id_execucao_previsao),
    ADD CONSTRAINT fk_tratado_previsao_ponto
        FOREIGN KEY (id_ponto)
        REFERENCES tratado_dimensao_ponto (id_ponto)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    ADD CONSTRAINT fk_tratado_previsao_execucao
        FOREIGN KEY (id_execucao_previsao)
        REFERENCES bruto_execucao_coleta (id_execucao_previsao)
        ON UPDATE RESTRICT ON DELETE RESTRICT;
