# Este módulo monta requisições e consulta a API Meteorológica da Open-Meteo.

import time
from datetime import datetime, timezone
from typing import Any

import requests

from codigo.coleta.cliente_http import extrair_payload_http

# Define o endpoint oficial de previsão meteorológica horária.
URL_API_METEOROLOGICA = "https://api.open-meteo.com/v1/forecast"

# Mantém os nomes externos que a API exige para as variáveis horárias.
VARIAVEIS_HORARIAS_METEOROLOGICAS = (
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
    "temperature_2m",
    "precipitation",
)


# Monta parâmetros explícitos para uma previsão horária na célula oceânica.
def montar_parametros_requisicao_meteorologica(
    latitude: float,
    longitude: float,
) -> dict[str, str | float]:
    # Solicita variáveis, UTC, unidades internas e seleção oceânica da célula.
    return {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(VARIAVEIS_HORARIAS_METEOROLOGICAS),
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "timezone": "GMT",
        "timeformat": "iso8601",
        # Omite `models` para usar a seleção automática padrão (Best Match) da API.
        "cell_selection": "sea",
    }


# Indica se um status HTTP permite nova tentativa automática da consulta.
def status_http_meteorologico_permite_nova_tentativa(status_http: int) -> bool:
    # Repete somente quando há limitação de frequência ou falha temporária do servidor.
    return status_http == 429 or 500 <= status_http <= 599


# Consulta um ponto e devolve todos os corpos HTTP recebidos durante as tentativas.
def consultar_previsao_meteorologica(
    latitude: float,
    longitude: float,
    quantidade_tentativas: int = 3,
    tempo_limite_conexao: float = 5,
    tempo_limite_leitura: float = 30,
) -> list[tuple[int, int, datetime, dict[str, Any]]]:
    # Exige ao menos uma tentativa para produzir um resultado de coleta.
    if quantidade_tentativas < 1:
        raise ValueError("quantidade_tentativas deve ser maior que zero")

    # Monta a consulta a partir das coordenadas cadastradas para o ponto.
    parametros = montar_parametros_requisicao_meteorologica(latitude, longitude)
    respostas: list[tuple[int, int, datetime, dict[str, Any]]] = []

    # Executa tentativas limitadas e conserva cada resposta HTTP recebida.
    for tentativa in range(1, quantidade_tentativas + 1):
        try:
            # Impõe limites separados de conexão e leitura em cada chamada.
            resposta = requests.get(
                URL_API_METEOROLOGICA,
                params=parametros,
                timeout=(tempo_limite_conexao, tempo_limite_leitura),
            )
            payload = extrair_payload_http(resposta)
            coletado_em = datetime.now(timezone.utc).replace(tzinfo=None)
            respostas.append((tentativa, resposta.status_code, coletado_em, payload))
        except requests.RequestException:
            # Aguarda com recuo exponencial quando a chamada falha sem resposta utilizável.
            if tentativa >= quantidade_tentativas:
                # Propaga a falha final para que o coletor registre o ponto.
                raise
            time.sleep(min(2 ** (tentativa - 1), 30))
            continue

        # Repete 429 e falhas 5xx enquanto ainda houver tentativas disponíveis.
        if (
            status_http_meteorologico_permite_nova_tentativa(resposta.status_code)
            and tentativa < quantidade_tentativas
        ):
            time.sleep(min(2 ** (tentativa - 1), 30))
            continue

        # Retorna todos os corpos recebidos para preservação na camada Bruta.
        return respostas

    # Protege o contrato de retorno caso a política de tentativas seja alterada.
    raise RuntimeError("A consulta terminou sem resposta nem erro registrado")
