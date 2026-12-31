# Este módulo resume notas diárias por praia sem misturar execuções.

import pandas as pd

# Lista campos necessários para agregar previsões diárias por ponto e execução.
COLUNAS_AGREGACAO_DIARIA = (
    "id_ponto",
    "id_execucao_previsao",
    "previsto_em",
    "nota_surfe_0_10",
)

# Lista nomes e ordem das colunas geradas para cada resumo diário.
COLUNAS_RESUMO_DIARIO = (
    "id_ponto",
    "id_execucao_previsao",
    "data_prevista_utc",
    "quantidade_horarios_previstos",
    "quantidade_notas_validas",
    "quantidade_horarios_sem_nota",
    "nota_minima_surfe_0_10",
    "nota_media_surfe_0_10",
    "nota_maxima_surfe_0_10",
    "melhor_horario_previsto_em",
)


# Agrega notas diárias mantendo praia e execução no grão.
def agregar_notas_diarias_por_praia(previsoes: pd.DataFrame) -> pd.DataFrame:
    # Exige identificador, execução, horário e nota para formar os grupos.
    colunas_ausentes = [coluna for coluna in COLUNAS_AGREGACAO_DIARIA if coluna not in previsoes.columns]
    if colunas_ausentes:
        # Impede agregação sem chaves ou medidas necessárias.
        raise ValueError(f"Colunas obrigatórias ausentes para agregação: {colunas_ausentes}")

    # Copia os dados para preservar o quadro fornecido pelo chamador.
    quadro = previsoes.loc[:, list(COLUNAS_AGREGACAO_DIARIA)].copy()

    # Normaliza timestamps para UTC e deriva a data pelo calendário UTC.
    quadro["previsto_em"] = pd.to_datetime(quadro["previsto_em"], utc=True)
    quadro["data_prevista_utc"] = quadro["previsto_em"].dt.date

    # Prepara linhas de saída, uma por praia, execução e dia UTC.
    resumos: list[dict[str, object]] = []
    chaves = ("id_ponto", "id_execucao_previsao", "data_prevista_utc")

    # Percorre grupos diários sem misturar praias ou versões da previsão.
    for (id_ponto, id_execucao, data_prevista), grupo in quadro.groupby(
        list(chaves),
        dropna=False,
        sort=True,
    ):
        # Seleciona apenas notas existentes para calcular estatísticas.
        notas_validas = grupo["nota_surfe_0_10"].dropna()

        # Escolhe o primeiro horário entre empates na maior nota do dia.
        if notas_validas.empty:
            # Mantém estatísticas nulas quando a previsão não tem notas calculadas.
            nota_minima = None
            nota_media = None
            nota_maxima = None
            melhor_horario = None
        else:
            # Ordena notas válidas por maior nota e horário mais cedo.
            horarios_com_nota = grupo.loc[
                grupo["nota_surfe_0_10"].notna(),
                ["previsto_em", "nota_surfe_0_10"],
            ].sort_values(
                ["nota_surfe_0_10", "previsto_em"],
                ascending=[False, True],
                kind="mergesort",
            )
            nota_minima = float(notas_validas.min())
            nota_media = float(notas_validas.mean())
            nota_maxima = float(notas_validas.max())
            melhor_horario = horarios_com_nota["previsto_em"].iloc[0]

        # Registra cobertura e medidas sem classificar a qualidade do dia.
        resumos.append(
            {
                "id_ponto": id_ponto,
                "id_execucao_previsao": id_execucao,
                "data_prevista_utc": data_prevista,
                "quantidade_horarios_previstos": len(grupo),
                "quantidade_notas_validas": len(notas_validas),
                "quantidade_horarios_sem_nota": int(grupo["nota_surfe_0_10"].isna().sum()),
                "nota_minima_surfe_0_10": nota_minima,
                "nota_media_surfe_0_10": nota_media,
                "nota_maxima_surfe_0_10": nota_maxima,
                "melhor_horario_previsto_em": melhor_horario,
            }
        )

    # Devolve um quadro vazio com esquema estável quando não há linhas de entrada.
    if not resumos:
        return pd.DataFrame(columns=COLUNAS_RESUMO_DIARIO)

    # Devolve resumos diários em ordem por praia, execução e data UTC.
    return pd.DataFrame(resumos, columns=COLUNAS_RESUMO_DIARIO)
