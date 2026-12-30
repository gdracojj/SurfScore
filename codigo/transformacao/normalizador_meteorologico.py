# Este módulo normaliza séries meteorológicas e as alinha às previsões marinhas.

from math import isfinite
from numbers import Real
from typing import Any

import pandas as pd

# Mapeia chaves externas para as colunas internas meteorológicas do SurfScore.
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

# Declara unidades esperadas para cada chave retornada pela API Meteorológica.
UNIDADES_METEOROLOGICAS_ESPERADAS = {
    "wind_speed_10m": "km/h",
    "wind_direction_10m": "°",
    "wind_gusts_10m": "km/h",
    "temperature_2m": "°C",
    "precipitation": "mm",
}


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

    # Converte ausências de medidas em nulos antes de fixar tipos temporais.
    resultado = resultado.astype(object).where(pd.notna(resultado), None)

    # Mantém chaves de horário como timestamps UTC tipados para junção com a fonte marinha.
    resultado["previsto_em"] = pd.to_datetime(resultado["previsto_em"], utc=True)
    resultado["coletado_em_meteorologico"] = pd.to_datetime(
        resultado["coletado_em_meteorologico"],
        utc=True,
    )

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


# Valida unidades, séries horárias e proveniência espacial de uma resposta.
def validar_resposta_meteorologica(
    payload: dict[str, Any],
    parametros_requisicao: dict[str, Any],
) -> dict[str, Any]:
    # Inicia coleção de inconsistências sem corrigir a resposta original.
    inconsistencias: list[dict[str, Any]] = []
    hourly = payload.get("hourly")
    unidades = payload.get("hourly_units")
    horarios = hourly.get("time") if isinstance(hourly, dict) else None

    # Confere metadados de unidades necessários para interpretar medidas.
    if not isinstance(unidades, dict):
        # Registra estrutura ausente de unidades horárias.
        inconsistencias.append(
            {"campo": "hourly_units", "valor": unidades, "motivo": "unidades_ausentes"}
        )
        unidades = {}

    # Valida todas as variáveis que a camada Tratada espera receber.
    for variavel_api, unidade_esperada in UNIDADES_METEOROLOGICAS_ESPERADAS.items():
        # Registra unidade ausente para a chave solicitada.
        if variavel_api not in unidades:
            inconsistencias.append(
                {"campo": variavel_api, "valor": None, "motivo": "unidade_ausente"}
            )
        # Registra unidade divergente sem converter silenciosamente os valores.
        elif unidades[variavel_api] != unidade_esperada:
            inconsistencias.append(
                {
                    "campo": variavel_api,
                    "valor": unidades[variavel_api],
                    "motivo": "unidade_inesperada",
                    "unidade_esperada": unidade_esperada,
                }
            )

        # Registra variável que o modelo não devolveu nesta resposta.
        if not isinstance(hourly, dict) or variavel_api not in hourly:
            inconsistencias.append(
                {"campo": variavel_api, "valor": None, "motivo": "variavel_nao_retornada"}
            )
            continue

        # Confere se a série é lista e tem o mesmo tamanho da série de horários.
        serie = hourly[variavel_api]
        if not isinstance(horarios, list) or not isinstance(serie, list):
            # Registra estrutura inválida para alinhamento horário.
            inconsistencias.append(
                {"campo": variavel_api, "valor": serie, "motivo": "serie_horaria_invalida"}
            )
            continue

        # Registra divergência de comprimento sem truncar nenhum array.
        if len(serie) != len(horarios):
            inconsistencias.append(
                {
                    "campo": variavel_api,
                    "valor": len(serie),
                    "motivo": "quantidade_horaria_divergente",
                    "quantidade_horarios": len(horarios),
                }
            )

        # Rejeita valores de medida não numéricos ou não finitos, mantendo nulos válidos.
        for indice_horario, valor in enumerate(serie):
            # Permite nulos explícitos sem imputar uma medida.
            if valor is None:
                continue

            # Registra qualquer elemento que não seja número real finito.
            if isinstance(valor, bool) or not isinstance(valor, Real) or not isfinite(float(valor)):
                inconsistencias.append(
                    {
                        "campo": variavel_api,
                        "indice_horario": indice_horario,
                        "valor": valor,
                        "motivo": "valor_horario_invalido",
                    }
                )

    # Confere timezone UTC solicitado e informado pela API.
    if payload.get("utc_offset_seconds") != 0:
        # Registra offset inesperado, incluindo ausência do metadado.
        inconsistencias.append(
            {
                "campo": "utc_offset_seconds",
                "valor": payload.get("utc_offset_seconds"),
                "motivo": "fuso_horario_inesperado",
            }
        )

    # Valida coordenadas efetivas como metadados de proveniência, sem exigir igualdade à entrada.
    coordenadas_efetivas: dict[str, Any] = {}
    for chave, minimo, maximo in (("latitude", -90, 90), ("longitude", -180, 180)):
        # Obtém a posição central da célula meteorológica usada pela API.
        valor = payload.get(chave)
        coordenadas_efetivas[chave] = valor

        # Rejeita coordenadas ausentes, não numéricas ou fora dos intervalos geográficos.
        if (
            isinstance(valor, bool)
            or not isinstance(valor, Real)
            or not isfinite(float(valor))
            or valor < minimo
            or valor > maximo
        ):
            inconsistencias.append(
                {"campo": chave, "valor": valor, "motivo": "coordenada_efetiva_invalida"}
            )

    # Devolve proveniência e ocorrências para registro e revisão posterior.
    return {
        "proveniencia": {
            "latitude_efetiva": coordenadas_efetivas["latitude"],
            "longitude_efetiva": coordenadas_efetivas["longitude"],
            "elevacao_efetiva_m": payload.get("elevation"),
            "fuso_horario": payload.get("timezone"),
            "deslocamento_utc_s": payload.get("utc_offset_seconds"),
            "unidades_horarias": unidades,
            "modelo_solicitado": parametros_requisicao.get("models", "auto"),
            "modelo_efetivo_informado": payload.get("model"),
        },
        "inconsistencias": inconsistencias,
    }
