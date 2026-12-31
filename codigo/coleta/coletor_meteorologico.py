# Este módulo coleta previsões meteorológicas para os pontos ativos em paralelo.

import logging
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import Any

import requests

from codigo.coleta.cliente_meteorologico import consultar_previsao_meteorologica

# Configura um registrador nomeado para acompanhar falhas por ponto.
registrador = logging.getLogger(__name__)

# Limita chamadas simultâneas para acelerar a coleta sem abrir concorrência irrestrita.
MAXIMO_CONSULTAS_SIMULTANEAS = 4


# Consulta um ponto e mantém o resultado associado ao seu identificador.
def _coletar_previsao_meteorologica_do_ponto(ponto: dict[str, Any]) -> list[dict[str, Any]]:
    # Prepara o registro individual para preservar a associação entre praia e resposta.
    respostas: list[dict[str, Any]] = []
    try:
        # Consulta o ponto pelas coordenadas cadastradas na configuração.
        tentativas = consultar_previsao_meteorologica(
            latitude=ponto["latitude"],
            longitude=ponto["longitude"],
        )
    except requests.Timeout as erro:
        # Registra o tempo limite do ponto sem cancelar as demais coletas.
        registrador.error("Tempo limite meteorológico ao consultar %s: %s", ponto["id_ponto"], erro)
        return [{
            "id_ponto": ponto["id_ponto"],
            "estado": "falha",
            "status_http": None,
            "numero_tentativa": None,
            "coletado_em": None,
            "resposta_original_json": None,
            "mensagem_erro": str(erro),
        }]
    except requests.RequestException as erro:
        # Registra falhas de rede sem interromper os outros pontos.
        registrador.error("Falha meteorológica de requisição para %s: %s", ponto["id_ponto"], erro)
        return [{
            "id_ponto": ponto["id_ponto"],
            "estado": "falha",
            "status_http": None,
            "numero_tentativa": None,
            "coletado_em": None,
            "resposta_original_json": None,
            "mensagem_erro": str(erro),
        }]

    # Percorre todas as respostas para manter tentativas repetidas na camada Bruta.
    for numero_tentativa, status_http, coletado_em, payload in tentativas:
        # Preserva o corpo JSON de qualquer resposta HTTP de erro.
        if status_http >= 400:
            registrador.error("API Meteorológica retornou HTTP %s para %s", status_http, ponto["id_ponto"])
            respostas.append({
                "id_ponto": ponto["id_ponto"],
                "estado": "falha_http",
                "status_http": status_http,
                "numero_tentativa": numero_tentativa,
                "coletado_em": coletado_em,
                "resposta_original_json": payload,
                "mensagem_erro": f"A API Meteorológica retornou HTTP {status_http}",
            })
        else:
            # Preserva as respostas recebidas para persistência Bruta.
            registrador.info(
                "Resposta meteorológica recebida para %s com HTTP %s",
                ponto["id_ponto"],
                status_http,
            )
            respostas.append({
                "id_ponto": ponto["id_ponto"],
                "estado": "sucesso",
                "status_http": status_http,
                "numero_tentativa": numero_tentativa,
                "coletado_em": coletado_em,
                "resposta_original_json": payload,
                "mensagem_erro": None,
            })

    # Devolve o resultado isolado para consolidação na ordem original dos pontos.
    return respostas


# Consulta os pontos ativos com concorrência limitada e resultados em ordem estável.
def coletar_previsoes_meteorologicas_dos_pontos(
    pontos: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # Evita criar um executor sem trabalhadores quando não há pontos ativos.
    if not pontos:
        return []

    inicio = perf_counter()
    with ThreadPoolExecutor(max_workers=min(MAXIMO_CONSULTAS_SIMULTANEAS, len(pontos))) as executor:
        # map limita tarefas simultâneas e mantém cada resposta ligada ao ponto de origem.
        lotes = executor.map(_coletar_previsao_meteorologica_do_ponto, pontos)
        respostas = [resposta for lote in lotes for resposta in lote]

    # Registra o tempo total da fonte sem incluir coordenadas nem payloads.
    registrador.info(
        "Coleta meteorológica concluída para %d pontos em %.2f s",
        len(pontos),
        perf_counter() - inicio,
    )
    return respostas
