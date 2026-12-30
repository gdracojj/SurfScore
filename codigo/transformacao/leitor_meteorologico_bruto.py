# Este módulo lê respostas HTTP meteorológicas bem-sucedidas da camada Bruta.

import json
from typing import Any

from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql


# Lê respostas HTTP 2xx de uma rodada e desserializa seus JSONs.
def carregar_respostas_meteorologicas_brutas(
    id_execucao_previsao: str,
) -> list[dict[str, Any]]:
    # Abre conexão e cursor com linhas nomeadas para mapear as colunas.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor(dictionary=True)

    try:
        # Seleciona respostas HTTP bem-sucedidas da UUID solicitada.
        cursor.execute(
            """
            SELECT id_resposta_meteorologica, id_execucao_previsao, id_ponto,
                   numero_tentativa, coletado_em, status_http, resposta_original_json
            FROM bruto_resposta_meteorologica
            WHERE id_execucao_previsao = %s
              AND status_http BETWEEN 200 AND 299
            ORDER BY id_ponto, numero_tentativa
            """,
            (id_execucao_previsao,),
        )

        # Obtém registros e converte JSON textual quando necessário.
        respostas = cursor.fetchall()
        for resposta in respostas:
            # Desserializa apenas quando o driver devolve o campo como texto.
            if isinstance(resposta["resposta_original_json"], str):
                resposta["resposta_original_json"] = json.loads(resposta["resposta_original_json"])

        # Retorna payloads prontos para expansão horária.
        return respostas
    finally:
        # Fecha os recursos mesmo quando a consulta ou desserialização falha.
        cursor.close()
        conexao.close()
