# Este módulo grava metadados da rodada e respostas originais no MySQL.

import json
import logging
import os
from typing import Any

import mysql.connector
from mysql.connector.connection import MySQLConnection

from codigo.coleta.metadados_execucao import MetadadosExecucao

# Configura um registrador sem expor parâmetros nem credenciais da conexão.
registrador = logging.getLogger(__name__)


# Abre uma conexão MySQL usando somente credenciais fornecidas pelo ambiente.
def abrir_conexao_mysql() -> MySQLConnection:
    # Lê credenciais privadas e valores locais padrão para host, porta e banco.
    usuario = os.getenv("MYSQL_USER")
    senha = os.getenv("MYSQL_PASSWORD")

    # Impede abrir uma conexão sem credenciais configuradas explicitamente.
    if not usuario or not senha:
        raise ValueError("Defina MYSQL_USER e MYSQL_PASSWORD no ambiente")

    # Abre a conexão com o banco configurado sem inserir segredos no código.
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "waveview"),
        user=usuario,
        password=senha,
    )


# Persiste o estado inicial antes de iniciar as chamadas às APIs.
def registrar_inicio_execucao(metadados: MetadadosExecucao) -> None:
    # Serializa os parâmetros agrupados por fonte para o tipo JSON do MySQL.
    parametros_json = json.dumps(metadados.parametros_requisicao, ensure_ascii=False)

    # Abre a conexão e o cursor para gravar a rodada inicial.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor()

    try:
        # Registra a UUID sem criar outra linha se o início for reprocessado.
        cursor.execute(
            """
            INSERT INTO bruto_execucao_coleta (
                id_execucao_previsao, iniciada_em, finalizada_em, estado,
                estado_fonte_maritima, estado_fonte_meteorologica,
                quantidade_registros_recebidos, mensagem_erro, parametros_requisicao
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE id_execucao_previsao = id_execucao_previsao
            """,
            (
                metadados.id_execucao_previsao,
                metadados.iniciada_em,
                metadados.finalizada_em,
                metadados.estado,
                metadados.estado_fonte_maritima,
                metadados.estado_fonte_meteorologica,
                metadados.quantidade_registros_recebidos,
                metadados.mensagem_erro,
                parametros_json,
            ),
        )

        # Confirma o início sem alterar uma execução que já exista.
        conexao.commit()
    except Exception:
        # Reverte a gravação inicial se o banco rejeitar a operação.
        conexao.rollback()
        registrador.exception("Falha ao registrar início da execução %s", metadados.id_execucao_previsao)
        raise
    finally:
        # Fecha cursor e conexão depois de confirmar ou reverter a operação.
        cursor.close()
        conexao.close()


# Persiste a execução e cada resposta HTTP sem duplicar ou sobrescrever respostas Brutas.
def persistir_execucao_e_respostas_brutas(
    metadados: MetadadosExecucao,
    respostas: list[dict[str, Any]],
) -> None:
    # Serializa estruturas JSON em UTF-8 para os campos JSON do MySQL.
    parametros_json = json.dumps(metadados.parametros_requisicao, ensure_ascii=False)

    # Abre a conexão e o cursor que executarão instruções SQL parametrizadas.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor()

    try:
        # Insere a rodada uma vez; um reprocessamento mantém o mesmo registro.
        cursor.execute(
            """
            INSERT INTO bruto_execucao_coleta (
                id_execucao_previsao, iniciada_em, finalizada_em, estado,
                estado_fonte_maritima, estado_fonte_meteorologica,
                quantidade_registros_recebidos, mensagem_erro, parametros_requisicao
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE id_execucao_previsao = id_execucao_previsao
            """,
            (
                metadados.id_execucao_previsao,
                metadados.iniciada_em,
                metadados.finalizada_em,
                metadados.estado,
                metadados.estado_fonte_maritima,
                metadados.estado_fonte_meteorologica,
                metadados.quantidade_registros_recebidos,
                metadados.mensagem_erro,
                parametros_json,
            ),
        )

        # Atualiza o estado final da mesma UUID sem criar outra execução.
        cursor.execute(
            """
            UPDATE bruto_execucao_coleta
            SET finalizada_em = %s,
                estado = %s,
                estado_fonte_maritima = %s,
                estado_fonte_meteorologica = %s,
                quantidade_registros_recebidos = %s,
                mensagem_erro = %s,
                parametros_requisicao = %s
            WHERE id_execucao_previsao = %s
            """,
            (
                metadados.finalizada_em,
                metadados.estado,
                metadados.estado_fonte_maritima,
                metadados.estado_fonte_meteorologica,
                metadados.quantidade_registros_recebidos,
                metadados.mensagem_erro,
                parametros_json,
                metadados.id_execucao_previsao,
            ),
        )

        # Percorre respostas HTTP; falhas sem resposta não possuem linha Bruta.
        for resposta in respostas:
            # Ignora falhas de transporte sem status HTTP, mantendo-as nos metadados.
            if resposta["status_http"] is None:
                continue

            # Insere cada tentativa uma vez e deixa a resposta existente intacta no replay.
            cursor.execute(
                """
                INSERT INTO bruto_resposta_maritima (
                    id_execucao_previsao, id_ponto, numero_tentativa,
                    coletado_em, status_http, resposta_original_json
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE id_resposta_bruta = id_resposta_bruta
                """,
                (
                    metadados.id_execucao_previsao,
                    resposta["id_ponto"],
                    resposta["numero_tentativa"],
                    resposta["coletado_em"],
                    resposta["status_http"],
                    json.dumps(resposta["resposta_original_json"], ensure_ascii=False),
                ),
            )

        # Confirma metadados e respostas como uma única transação.
        conexao.commit()
        registrador.info("Execução %s persistida na camada Bruta", metadados.id_execucao_previsao)
    except Exception:
        # Reverte a transação inteira se alguma gravação falhar.
        conexao.rollback()
        registrador.exception("Falha ao persistir execução %s", metadados.id_execucao_previsao)
        raise
    finally:
        # Fecha recursos de banco mesmo quando a transação falha.
        cursor.close()
        conexao.close()
