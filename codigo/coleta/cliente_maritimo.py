# Este módulo monta requisições e consulta a API Marinha da Open-Meteo.

from typing import Any

import requests

# Define o endpoint oficial usado para buscar as previsões marinhas.
URL_API_MARINHA = "https://marine-api.open-meteo.com/v1/marine"

# Lista as variáveis horárias solicitadas; os nomes são mantidos como exigidos pela API.
VARIAVEIS_HORARIAS_MARINHAS = (
    "wave_height",
    "wave_direction",
    "wave_period",
    "wave_peak_period",
    "wind_wave_height",
    "wind_wave_direction",
    "wind_wave_period",
    "swell_wave_height",
    "swell_wave_direction",
    "swell_wave_period",
    "swell_wave_peak_period",
    "secondary_swell_wave_height",
    "secondary_swell_wave_direction",
    "secondary_swell_wave_period",
)


# Monta os parâmetros para um ponto, preferindo a célula oceânica validada.
def montar_parametros_requisicao(latitude: float, longitude: float) -> dict[str, str | float]:
    # Retorna coordenadas, variáveis e convenções temporais solicitadas à API.
    return {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(VARIAVEIS_HORARIAS_MARINHAS),
        "timezone": "GMT",
        "timeformat": "iso8601",
        "cell_selection": "sea",
    }


# Consulta um ponto e devolve o corpo JSON sem transformar suas chaves originais.
def consultar_previsao_maritima(latitude: float, longitude: float) -> dict[str, Any]:
    # Monta a consulta a partir das coordenadas cadastradas para o ponto.
    parametros = montar_parametros_requisicao(latitude, longitude)

    # Executa a chamada com limites para conexão e leitura da resposta.
    resposta = requests.get(URL_API_MARINHA, params=parametros, timeout=(5, 30))

    # Interrompe a consulta quando o servidor devolve um status HTTP de erro.
    resposta.raise_for_status()

    # Preserva a estrutura JSON da API para as etapas seguintes do pipeline.
    return resposta.json()
