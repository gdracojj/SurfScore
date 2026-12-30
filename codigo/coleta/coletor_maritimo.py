# Este módulo coleta previsões marinhas para cada ponto ativo do cadastro.

from typing import Any

from codigo.coleta.cliente_maritimo import consultar_previsao_maritima


# Consulta a API Marinha uma vez para cada ponto e associa a resposta ao identificador.
def coletar_previsoes_dos_pontos(pontos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # Prepara a coleção que manterá juntas a praia e a resposta original da API.
    respostas: list[dict[str, Any]] = []

    # Percorre os pontos ativos recebidos do leitor de configuração.
    for ponto in pontos:
        # Faz a requisição usando as coordenadas cadastradas para esse ponto.
        payload = consultar_previsao_maritima(
            latitude=ponto["latitude"],
            longitude=ponto["longitude"],
        )

        # Associa o JSON original ao identificador usado nas tabelas do WaveView.
        respostas.append({"id_ponto": ponto["id_ponto"], "payload": payload})

    # Devolve as respostas na mesma ordem dos pontos de entrada.
    return respostas
