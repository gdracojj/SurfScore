-- Acelera consultas de acompanhamento de execuções por horário de início.
CREATE INDEX idx_bruto_execucao_iniciada_em
    ON bruto_execucao_coleta (iniciada_em);

-- Acelera consultas do histórico bruto por horário de recebimento.
CREATE INDEX idx_bruto_resposta_coletado_em
    ON bruto_resposta_maritima (coletado_em);

-- Acelera consultas de janelas previstas, inclusive comparações entre praias.
CREATE INDEX idx_tratado_previsao_previsto_em
    ON tratado_previsao_maritima (previsto_em);
