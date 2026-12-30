# Este módulo coleta previsões marinhas para cada ponto ativo do cadastro.

import logging
from typing import Any

import requests

from codigo.coleta.cliente_maritimo import consultar_previsao_maritima

# Configura um registrador nomeado para acompanhar falhas por ponto.
registrador = logging.getLogger(__name__)

# Consulta cada ponto ativo e devolve sucesso ou falha sem interromper os demais.
def coletar_previsoes_dos_pontos(pontos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prepara resultados com estado individual para cada ponto monitorado.
    respostas: list[dict[str, Any]] = []

    # Percorre os pontos ativos recebidos do leitor de configuração.
    for ponto in pontos:
        try:
            # Faz a requisição usando as coordenadas cadastradas para esse ponto.
            tentativas = consultar_previsao_maritima(
                latitude=ponto["latitude"],
                longitude=ponto["longitude"],
            )
        except requests.Timeout as erro:
            # Registra o tempo limite do ponto sem cancelar as demais coletas.
            registrador.error("Tempo limite ao consultar %s: %s", ponto["id_ponto"], erro)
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
            # Registra falhas de conexão e de protocolo sem cancelar as demais coletas.
            registrador.error("Falha de requisição para %s: %s", ponto["id_ponto"], erro)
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

        # Percorre todos os corpos HTTP para manter tentativas repetidas na camada Bruta.
        for numero_tentativa, status_http, coletado_em, payload in tentativas:
            # Se o status indicar falha, preserva o JSON e registra o erro da fonte.
            if status_http >= 400:
                registrador.error("API Marinha retornou HTTP %s para %s", status_http, ponto["id_ponto"])
                respostas.append(
                    {
                        "id_ponto": ponto["id_ponto"],
                        "estado": "falha_http",
                        "status_http": status_http,
                        "numero_tentativa": numero_tentativa,
                        "coletado_em": coletado_em,
                        "resposta_original_json": payload,
                        "mensagem_erro": f"A API Marinha retornou HTTP {status_http}",
                    }
                )
            else:
                # Registra respostas aceitas e mantém o payload para armazenamento Bruto.
                registrador.info("Resposta recebida para %s com HTTP %s", ponto["id_ponto"], status_http)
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

    # Devolve todos os resultados para que falhas e sucessos possam ser persistidos.
    return respostas
