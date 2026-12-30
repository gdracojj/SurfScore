# Este módulo carrega respostas marinhas bem-sucedidas da camada Bruta.

import json
from typing import Any

from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql


# Lê respostas HTTP de sucesso para uma rodada e converte o JSON do MySQL em objetos Python.
def carregar_respostas_maritimas_brutas(id_execucao_previsao: str) -> list[dict[str, Any]]:
    # Abre a conexão e o cursor com linhas nomeadas para facilitar o mapeamento.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor(dictionary=True)

    try:
        # Seleciona somente respostas HTTP bem-sucedidas da UUID solicitada.
        cursor.execute(
            """
            SELECT id_resposta_bruta, id_execucao_previsao, id_ponto,
                   numero_tentativa, coletado_em, status_http, resposta_original_json
            FROM bruto_resposta_maritima
            WHERE id_execucao_previsao = %s
              AND status_http BETWEEN 200 AND 299
            ORDER BY id_ponto, numero_tentativa
            """,
            (id_execucao_previsao,),
        )

        # Lê os registros selecionados e converte texto JSON quando o driver o retorna como texto.
        respostas = cursor.fetchall()
        for resposta in respostas:
            # Desserializa o valor JSON apenas quando o conector retorna uma string.
            if isinstance(resposta["resposta_original_json"], str):
                resposta["resposta_original_json"] = json.loads(resposta["resposta_original_json"])

        # Retorna os registros com payloads JSON prontos para transformação horária.
        return respostas
    finally:
        # Fecha recursos de leitura mesmo quando a consulta ou desserialização falha.
        cursor.close()
        conexao.close()
