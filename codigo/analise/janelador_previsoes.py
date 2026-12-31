# Este módulo reúne horários consecutivos com ondas previstas acima de flat.

from datetime import timedelta

import pandas as pd

# Declara campos necessários para construir janelas de previsões não flat.
COLUNAS_JANELAMENTO = (
    "id_ponto",
    "id_execucao_previsao",
    "previsto_em",
    "nota_surfe_0_10",
)

# Declara campos de saída para resumir cada janela horária.
COLUNAS_SAIDA_JANELAS = (
    "id_ponto",
    "id_execucao_previsao",
    "inicio_previsto_em",
    "fim_previsto_em",
    "quantidade_horarios",
    "nota_minima_surfe_0_10",
    "nota_media_surfe_0_10",
    "nota_maxima_surfe_0_10",
)


# Gera janelas contíguas com nota positiva por praia e execução.
def gerar_janelas_com_onda_prevista(previsoes: pd.DataFrame) -> pd.DataFrame:
    # Exige ponto, execução, horário e nota para identificar janelas.
    colunas_ausentes = [coluna for coluna in COLUNAS_JANELAMENTO if coluna not in previsoes.columns]
    if colunas_ausentes:
        # Impede janelas sem proveniência ou sem nota de surfe.
        raise ValueError(f"Colunas obrigatórias ausentes para janelas: {colunas_ausentes}")

    # Seleciona apenas notas acima de zero, mantendo nulos fora da janela.
    com_onda = previsoes.loc[
        previsoes["nota_surfe_0_10"].notna()
        & (previsoes["nota_surfe_0_10"] > 0),
        list(COLUNAS_JANELAMENTO),
    ].copy()

    # Cria saída vazia com esquema estável quando todas as notas são nulas ou flat.
    if com_onda.empty:
        return pd.DataFrame(columns=COLUNAS_SAIDA_JANELAS)

    # Normaliza timestamps para UTC antes de verificar continuidade horária.
    com_onda["previsto_em"] = pd.to_datetime(com_onda["previsto_em"], utc=True)

    # Ordena séries para que cada grupo possa ser dividido por lacunas horárias.
    com_onda = com_onda.sort_values(
        ["id_ponto", "id_execucao_previsao", "previsto_em"],
        kind="mergesort",
    )

    # Prepara registros resultantes, um por sequência horária sem lacunas.
    janelas: list[dict[str, object]] = []

    # Percorre praia e execução sem misturar históricos ou locais.
    for (id_ponto, id_execucao), grupo in com_onda.groupby(
        ["id_ponto", "id_execucao_previsao"],
        sort=False,
    ):
        # Separa janelas quando dois horários sucessivos diferem de uma hora.
        grupo = grupo.sort_values("previsto_em", kind="mergesort").copy()
        diferencas = grupo["previsto_em"].diff()
        grupo["id_janela_temporaria"] = (diferencas != timedelta(hours=1)).cumsum()

        # Resume cada bloco contíguo de notas positivas.
        for _, janela in grupo.groupby("id_janela_temporaria", sort=False):
            # Registra limites e estatísticas sem classificar a janela como boa ou ruim.
            janelas.append(
                {
                    "id_ponto": id_ponto,
                    "id_execucao_previsao": id_execucao,
                    "inicio_previsto_em": janela["previsto_em"].iloc[0],
                    "fim_previsto_em": janela["previsto_em"].iloc[-1],
                    "quantidade_horarios": len(janela),
                    "nota_minima_surfe_0_10": float(janela["nota_surfe_0_10"].min()),
                    "nota_media_surfe_0_10": float(janela["nota_surfe_0_10"].mean()),
                    "nota_maxima_surfe_0_10": float(janela["nota_surfe_0_10"].max()),
                }
            )

    # Devolve janelas em ordem previsível por praia e horário inicial.
    return pd.DataFrame(janelas, columns=COLUNAS_SAIDA_JANELAS).sort_values(
        ["id_ponto", "inicio_previsto_em"],
        kind="mergesort",
    ).reset_index(drop=True)
