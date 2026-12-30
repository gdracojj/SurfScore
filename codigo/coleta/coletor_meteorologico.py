# Este módulo coleta previsões meteorológicas para cada ponto ativo.

import logging
from typing import Any

import requests

from codigo.coleta.cliente_meteorologico import consultar_previsao_meteorologica

# Configura um registrador nomeado para acompanhar falhas por ponto.
registrador = logging.getLogger(__name__)


# Consulta cada ponto ativo e devolve sucesso ou falha sem interromper os demais.
def coletar_previsoes_meteorologicas_dos_pontos(
    pontos: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # Prepara resultados com estado individual para cada ponto monitorado.
    respostas: list[dict[str, Any]] = []

    # Percorre os pontos ativos recebidos do leitor de configuração.
    for ponto in pontos:
        try:
            # Consulta o ponto pelas coordenadas cadastradas na configuração.
            tentativas = consultar_previsao_meteorologica(
                latitude=ponto["latitude"],
                longitude=ponto["longitude"],
            )
        except requests.Timeout as erro:
            # Registra o tempo limite do ponto sem cancelar as demais coletas.
            registrador.error("Tempo limite meteorológico ao consultar %s: %s", ponto["id_ponto"], erro)
            respostas.append(
                {
                    "id_ponto": ponto["id_ponto"],
                    "estado": "falha",
                    "status_http": None,
                    "numero_tentativa": None,
                    "coletado_em": None,
                    "resposta_original_json": None,
                    "mensagem_erro": str(erro),
                }
            )
            continue
        except requests.RequestException as erro:
            # Registra falhas de rede sem interromper os outros pontos.
            registrador.error("Falha meteorológica de requisição para %s: %s", ponto["id_ponto"], erro)
            respostas.append(
                {
                    "id_ponto": ponto["id_ponto"],
                    "estado": "falha",
                    "status_http": None,
                    "numero_tentativa": None,
                    "coletado_em": None,
                    "resposta_original_json": None,
                    "mensagem_erro": str(erro),
                }
            )
            continue

        # Percorre todas as respostas para manter tentativas repetidas na camada Bruta.
        for numero_tentativa, status_http, coletado_em, payload in tentativas:
            # Preserva o corpo JSON de qualquer resposta HTTP de erro.
            if status_http >= 400:
                registrador.error("API Meteorológica retornou HTTP %s para %s", status_http, ponto["id_ponto"])
                respostas.append(
                    {
                        "id_ponto": ponto["id_ponto"],
                        "estado": "falha_http",
                        "status_http": status_http,
                        "numero_tentativa": numero_tentativa,
                        "coletado_em": coletado_em,
                        "resposta_original_json": payload,
                        "mensagem_erro": f"A API Meteorológica retornou HTTP {status_http}",
                    }
                )
            else:
                # Registra respostas recebidas e mantém o JSON para persistência Bruta.
                registrador.info("Resposta meteorológica recebida para %s com HTTP %s", ponto["id_ponto"], status_http)
                respostas.append(
                    {
                        "id_ponto": ponto["id_ponto"],
                        "estado": "sucesso",
                        "status_http": status_http,
                        "numero_tentativa": numero_tentativa,
                        "coletado_em": coletado_em,
                        "resposta_original_json": payload,
                        "mensagem_erro": None,
                    }
                )

    # Devolve resultados para persistência e atualização dos estados por fonte.
    return respostas
