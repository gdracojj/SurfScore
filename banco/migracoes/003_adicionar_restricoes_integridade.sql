-- Restringe coordenadas a intervalos geográficos válidos.
ALTER TABLE tratado_dimensao_ponto
    ADD CONSTRAINT ck_tratado_ponto_latitude
        CHECK (latitude BETWEEN -90 AND 90),
    ADD CONSTRAINT ck_tratado_ponto_longitude
        CHECK (longitude BETWEEN -180 AND 180);

-- Garante que uma rodada não termine antes de começar.
ALTER TABLE bruto_execucao_coleta
    ADD CONSTRAINT ck_bruto_execucao_cronologia
        CHECK (finalizada_em IS NULL OR finalizada_em >= iniciada_em);

-- Limita o valor persistido ao intervalo de códigos HTTP.
ALTER TABLE bruto_resposta_maritima
    ADD CONSTRAINT ck_bruto_resposta_status_http
        CHECK (status_http BETWEEN 100 AND 599);

-- Evita medidas físicas negativas sem impor limiares de qualidade de surfe.
ALTER TABLE tratado_previsao_maritima
    ADD CONSTRAINT ck_tratado_previsao_medidas_nao_negativas
        CHECK (
            (altura_onda_m IS NULL OR altura_onda_m >= 0)
            AND (periodo_onda_s IS NULL OR periodo_onda_s >= 0)
            AND (altura_ondulacao_m IS NULL OR altura_ondulacao_m >= 0)
            AND (periodo_ondulacao_s IS NULL OR periodo_ondulacao_s >= 0)
            AND (periodo_pico_ondulacao_s IS NULL OR periodo_pico_ondulacao_s >= 0)
            AND (altura_ondulacao_secundaria_m IS NULL OR altura_ondulacao_secundaria_m >= 0)
            AND (altura_onda_de_vento_m IS NULL OR altura_onda_de_vento_m >= 0)
            AND (velocidade_vento_10m_kmh IS NULL OR velocidade_vento_10m_kmh >= 0)
            AND (rajadas_vento_10m_kmh IS NULL OR rajadas_vento_10m_kmh >= 0)
            AND (precipitacao_mm IS NULL OR precipitacao_mm >= 0)
        );
