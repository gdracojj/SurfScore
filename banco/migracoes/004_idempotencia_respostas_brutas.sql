-- Identifica cada tentativa HTTP para preservar retentativas sem duplicar reprocessamentos.
ALTER TABLE bruto_resposta_maritima
    ADD COLUMN numero_tentativa SMALLINT UNSIGNED NOT NULL DEFAULT 1
        COMMENT 'Número da tentativa HTTP dentro da rodada' AFTER id_ponto,
    ADD CONSTRAINT uq_bruto_resposta_execucao_ponto_tentativa
        UNIQUE (id_execucao_previsao, id_ponto, numero_tentativa);
