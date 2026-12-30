# Este módulo normaliza séries meteorológicas e as alinha às previsões marinhas.

from typing import Any

import pandas as pd

# Mapeia chaves externas para as colunas internas meteorológicas do WaveView.
MAPEAMENTO_VARIAVEIS_METEOROLOGICAS = {
    "time": "previsto_em",
    "wind_speed_10m": "velocidade_vento_10m_kmh",
    "wind_direction_10m": "direcao_vento_10m_graus",
    "wind_gusts_10m": "rajadas_vento_10m_kmh",
    "temperature_2m": "temperatura_2m_c",
    "precipitation": "precipitacao_mm",
}

# Lista as cinco colunas meteorológicas tipadas que podem ser preenchidas.
COLUNAS_METEOROLOGICAS_TRATADAS = (
    "velocidade_vento_10m_kmh",
    "direcao_vento_10m_graus",
    "rajadas_vento_10m_kmh",
    "temperatura_2m_c",
    "precipitacao_mm",
)

# Define as chaves internas usadas para alinhar duas fontes na mesma previsão.
CHAVES_ALINHAMENTO = ("id_ponto", "id_execucao_previsao", "previsto_em")


# Expande arrays horários de uma resposta meteorológica em linhas.
def normalizar_series_horarias_meteorologicas(
    resposta_bruta: dict[str, Any],
) -> pd.DataFrame:
    # Obtém payload bruto e constrói uma linha para cada horário previsto.
    payload = resposta_bruta["resposta_original_json"]
    quadro = pd.DataFrame(payload["hourly"])

    # Anexa proveniência da praia e execução a cada linha horária.
    quadro.insert(0, "coletado_em_meteorologico", resposta_bruta["coletado_em"])
    quadro.insert(0, "id_execucao_previsao", resposta_bruta["id_execucao_previsao"])
    quadro.insert(0, "id_ponto", resposta_bruta["id_ponto"])

    # Devolve séries horárias com chaves da API ainda disponíveis.
    return quadro


# Renomeia variáveis externas para as colunas internas em português.
def converter_para_colunas_meteorologicas(quadro: pd.DataFrame) -> pd.DataFrame:
    # Copia dados para manter o DataFrame de origem inalterado.
    resultado = quadro.copy()

    # Aplica o mapeamento e preserva as demais colunas de proveniência.
    resultado = resultado.rename(columns=MAPEAMENTO_VARIAVEIS_METEOROLOGICAS)

    # Garante as cinco colunas meteorológicas mesmo quando a API omite alguma.
    for coluna in COLUNAS_METEOROLOGICAS_TRATADAS:
        # Representa variável ausente como nulo para manter esquema consistente.
        if coluna not in resultado.columns:
            resultado[coluna] = None

    # Converte horários para UTC e mantém lacunas como None.
    resultado["previsto_em"] = pd.to_datetime(resultado["previsto_em"], utc=True)
    resultado["coletado_em_meteorologico"] = pd.to_datetime(
        resultado["coletado_em_meteorologico"],
        utc=True,
    )
    resultado = resultado.astype(object).where(pd.notna(resultado), None)

    # Devolve colunas meteorológicas alinháveis à fonte marinha.
    return resultado


# Alinha previsões meteorológicas pela praia, execução e horário previsto.
def alinhar_previsoes_meteorologicas(
    previsoes_marinhas: pd.DataFrame,
    previsoes_meteorologicas: pd.DataFrame,
) -> pd.DataFrame:
    # Exige chaves de grão em ambos os quadros antes da junção.
    for quadro, nome_fonte in (
        (previsoes_marinhas, "marinhas"),
        (previsoes_meteorologicas, "meteorológicas"),
    ):
        # Identifica chaves ausentes para não alinhar dados por posição.
        colunas_ausentes = [coluna for coluna in CHAVES_ALINHAMENTO if coluna not in quadro.columns]
        if colunas_ausentes:
            # Interrompe a junção se a fonte não tiver chaves completas.
            raise ValueError(f"Colunas de alinhamento ausentes nas previsões {nome_fonte}: {colunas_ausentes}")

    # Valida uma correspondência por chave e preserva todas as linhas marinhas.
    resultado = previsoes_marinhas.merge(
        previsoes_meteorologicas[
            list(CHAVES_ALINHAMENTO) + list(COLUNAS_METEOROLOGICAS_TRATADAS)
        ],
        on=list(CHAVES_ALINHAMENTO),
        how="left",
        validate="one_to_one",
        suffixes=("", "_meteorologico"),
    )

    # Mantém variáveis meteorológicas sem correspondência como nulos SQL.
    for coluna in COLUNAS_METEOROLOGICAS_TRATADAS:
        # Adiciona coluna anulável se o quadro meteorológico vier vazio.
        if coluna not in resultado.columns:
            resultado[coluna] = None
        # Converte NaN da junção para nulos que o persistidor pode gravar.
        resultado[coluna] = resultado[coluna].astype(object).where(pd.notna(resultado[coluna]), None)

    # Devolve previsões marinhas com dados meteorológicos alinhados por grão.
    return resultado
