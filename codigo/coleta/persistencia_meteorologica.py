# Este módulo preserva respostas da API Meteorológica na camada Bruta.

import json
import logging
from typing import Any

from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql

# Configura um registrador sem expor payloads completos nem credenciais.
registrador = logging.getLogger(__name__)


# Persiste respostas HTTP meteorológicas sem duplicar ou sobrescrever tentativas.
def persistir_respostas_meteorologicas_brutas(
    id_execucao_previsao: str,
    respostas: list[dict[str, Any]],
) -> int:
    # Abre conexão e cursor para gravar respostas em uma transação.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor()
    quantidade_inserida = 0

    try:
        # Percorre respostas e ignora falhas de transporte sem status HTTP.
        for resposta in respostas:
            # Falhas sem resposta HTTP permanecem no resultado do coletor.
            if resposta["status_http"] is None:
                continue

            # Insere cada tentativa uma vez e mantém a resposta anterior no replay.
            cursor.execute(
                """
                INSERT INTO bruto_resposta_meteorologica (
                    id_execucao_previsao, id_ponto, numero_tentativa,
                    coletado_em, status_http, resposta_original_json
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    id_resposta_meteorologica = id_resposta_meteorologica
                """,
                (
                    id_execucao_previsao,
                    resposta["id_ponto"],
                    resposta["numero_tentativa"],
                    resposta["coletado_em"],
                    resposta["status_http"],
                    json.dumps(resposta["resposta_original_json"], ensure_ascii=False),
                ),
            )
            quantidade_inserida += max(cursor.rowcount, 0)

        # Confirma as respostas meteorológicas da rodada como um único lote.
        conexao.commit()

        # Retorna o total de linhas novas registradas no lote inteiro.
        return quantidade_inserida
    except Exception:
        # Reverte o lote inteiro quando alguma resposta não pode ser gravada.
        conexao.rollback()
        registrador.exception("Falha ao persistir respostas meteorológicas da execução %s", id_execucao_previsao)
        raise
    finally:
        # Fecha cursor e conexão em sucesso ou falha.
        cursor.close()
        conexao.close()
