# Este módulo monta requisições e consulta a API Marinha da Open-Meteo.

import time
from datetime import datetime, timezone
from typing import Any

import requests

from codigo.coleta.cliente_http import extrair_payload_http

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
        "length_unit": "metric",
        "timezone": "GMT",
        "timeformat": "iso8601",
        "cell_selection": "sea",
    }


# Indica se um status HTTP permite nova tentativa automática da consulta.
def status_http_permite_nova_tentativa(status_http: int) -> bool:
    # Repete somente quando há limitação de frequência ou falha temporária do servidor.
    return status_http == 429 or 500 <= status_http <= 599


# Consulta um ponto e devolve todos os corpos HTTP recebidos durante as tentativas.
def consultar_previsao_maritima(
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
    parametros = montar_parametros_requisicao(latitude, longitude)
    respostas: list[tuple[int, int, datetime, dict[str, Any]]] = []

    # Executa as tentativas limitadas e conserva cada resposta HTTP recebida.
    for tentativa in range(1, quantidade_tentativas + 1):
        try:
            # Impõe limites separados para conexão e leitura de cada chamada.
            resposta = requests.get(
                URL_API_MARINHA,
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
        if status_http_permite_nova_tentativa(resposta.status_code) and tentativa < quantidade_tentativas:
            time.sleep(min(2 ** (tentativa - 1), 30))
            continue

        # Retorna todos os corpos recebidos para que a camada Bruta preserve as tentativas.
        return respostas

    # Protege o contrato de retorno caso a política de tentativas seja alterada.
    raise RuntimeError("A consulta terminou sem resposta nem erro registrado")
