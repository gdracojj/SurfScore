# Este módulo executa uma rodada completa de coleta e transformação para uso local.

import logging
from typing import Any

import pandas as pd

from codigo.coleta.cliente_maritimo import montar_parametros_requisicao
from codigo.coleta.cliente_meteorologico import montar_parametros_requisicao_meteorologica
from codigo.coleta.coletor_maritimo import coletar_previsoes_dos_pontos
from codigo.coleta.coletor_meteorologico import coletar_previsoes_meteorologicas_dos_pontos
from codigo.coleta.identificador_execucao import gerar_id_execucao_previsao
from codigo.coleta.leitor_pontos import carregar_pontos_ativos
from codigo.coleta.metadados_execucao import criar_metadados_execucao, finalizar_metadados_execucao
from codigo.coleta.persistencia_bruta import persistir_execucao_e_respostas_brutas, registrar_inicio_execucao
from codigo.coleta.persistencia_meteorologica import persistir_respostas_meteorologicas_brutas
from codigo.transformacao.leitor_bruto import carregar_respostas_maritimas_brutas
from codigo.transformacao.leitor_meteorologico_bruto import carregar_respostas_meteorologicas_brutas
from codigo.transformacao.normalizador_maritimo import (
    converter_para_colunas_internas,
    normalizar_series_horarias,
    padronizar_timestamps_e_unidades,
)
from codigo.transformacao.normalizador_meteorologico import (
    CHAVES_ALINHAMENTO,
    COLUNAS_METEOROLOGICAS_TRATADAS,
    alinhar_previsoes_meteorologicas,
    converter_para_colunas_meteorologicas,
    normalizar_series_horarias_meteorologicas,
    validar_resposta_meteorologica,
)
from codigo.transformacao.persistencia_tratada import persistir_previsoes_maritimas
from codigo.transformacao.verificador_qualidade import verificar_qualidade_previsoes

# Configura registros operacionais sem imprimir credenciais ou payloads das APIs.
registrador = logging.getLogger(__name__)


# Resume a disponibilidade de uma fonte para os pontos ativos.
def resumir_estado_fonte(respostas: list[dict[str, Any]], quantidade_pontos: int) -> str:
    # Conta pontos com ao menos uma resposta HTTP de sucesso.
    pontos_sucesso = {resposta["id_ponto"] for resposta in respostas if resposta["estado"] == "sucesso"}
    # Diferencia sucesso completo, parcial e falha geral da fonte.
    if len(pontos_sucesso) == quantidade_pontos:
        return "sucesso"
    if pontos_sucesso:
        return "parcial"
    return "falha"


# Executa coleta, preservação Bruta, validação e gravação Tratada com uma UUID.
def executar_pipeline() -> dict[str, Any]:
    # Carrega pontos e prepara parâmetros individualizados para ambas as fontes.
    pontos = carregar_pontos_ativos()
    id_execucao = gerar_id_execucao_previsao()
    parametros = {
        ponto["id_ponto"]: {
            "maritima": montar_parametros_requisicao(ponto["latitude"], ponto["longitude"]),
            "meteorologica": montar_parametros_requisicao_meteorologica(ponto["latitude"], ponto["longitude"]),
        }
        for ponto in pontos
    }
    metadados = criar_metadados_execucao(id_execucao, parametros)
    registrar_inicio_execucao(metadados)
    respostas_marinhas: list[dict[str, Any]] = []
    respostas_meteorologicas: list[dict[str, Any]] = []
    try:
        # Consulta as duas fontes para todos os pontos cadastrados.
        respostas_marinhas = coletar_previsoes_dos_pontos(pontos)
        respostas_meteorologicas = coletar_previsoes_meteorologicas_dos_pontos(pontos)
        estado_maritimo = resumir_estado_fonte(respostas_marinhas, len(pontos))
        estado_meteorologico = resumir_estado_fonte(respostas_meteorologicas, len(pontos))
        estado_geral = "sucesso" if estado_maritimo == estado_meteorologico == "sucesso" else "parcial"
        # Preserva respostas HTTP e estado da rodada antes de transformar os payloads.
        finalizar_metadados_execucao(
            metadados, estado_geral, estado_maritimo,
            len(respostas_marinhas) + len(respostas_meteorologicas),
            estado_fonte_meteorologica=estado_meteorologico,
        )
        persistir_execucao_e_respostas_brutas(metadados, respostas_marinhas)
        persistir_respostas_meteorologicas_brutas(id_execucao, respostas_meteorologicas)

        # Lê as respostas marinhas persistidas e normaliza séries em UTC.
        respostas_brutas = carregar_respostas_maritimas_brutas(id_execucao)
        if not respostas_brutas:
            raise RuntimeError("Nenhuma resposta marinha HTTP 2xx foi recebida")
        quadros_marinhos = [
            padronizar_timestamps_e_unidades(
                converter_para_colunas_internas(normalizar_series_horarias(resposta))
            )
            for resposta in respostas_brutas
        ]
        previsoes_marinhas = pd.concat(quadros_marinhos, ignore_index=True)

        # Valida e expande respostas meteorológicas bem-sucedidas preservadas em Bruta.
        quadros_meteorologicos = []
        for resposta in carregar_respostas_meteorologicas_brutas(id_execucao):
            # Obtém parâmetros do ponto para validar unidade, fuso e proveniência.
            parametros_ponto = parametros[resposta["id_ponto"]]["meteorologica"]
            validacao = validar_resposta_meteorologica(resposta["resposta_original_json"], parametros_ponto)
            if validacao["inconsistencias"]:
                registrador.warning("Resposta meteorológica inconsistente para %s", resposta["id_ponto"])
                continue
            quadro_ponto = normalizar_series_horarias_meteorologicas(resposta)
            quadros_meteorologicos.append(converter_para_colunas_meteorologicas(quadro_ponto))
        if quadros_meteorologicos:
            previsoes_meteorologicas = pd.concat(quadros_meteorologicos, ignore_index=True)
        else:
            # Mantém esquema de alinhamento com medidas meteorológicas ausentes.
            previsoes_meteorologicas = pd.DataFrame(columns=[*CHAVES_ALINHAMENTO, *COLUNAS_METEOROLOGICAS_TRATADAS])
        alinhadas = alinhar_previsoes_meteorologicas(previsoes_marinhas, previsoes_meteorologicas)
        relatorio = verificar_qualidade_previsoes(alinhadas)
        if relatorio["inconsistencias"]:
            raise ValueError(f"A qualidade encontrou {relatorio['quantidade_inconsistencias']} inconsistências")
        quantidade_tratada = persistir_previsoes_maritimas(alinhadas)
        # Finaliza novamente a execução para incluir falhas parciais de fonte.
        finalizar_metadados_execucao(
            metadados, estado_geral, estado_maritimo,
            len(respostas_marinhas) + len(respostas_meteorologicas),
            estado_fonte_meteorologica=estado_meteorologico,
        )
        persistir_execucao_e_respostas_brutas(metadados, respostas_marinhas)
        return {"id_execucao_previsao": id_execucao, "estado": estado_geral, "quantidade_tratada": quantidade_tratada}
    except Exception as erro:
        # Registra falha final da rodada sem apagar respostas que já chegaram.
        finalizar_metadados_execucao(
            metadados, "falha", resumir_estado_fonte(respostas_marinhas, len(pontos)),
            len(respostas_marinhas) + len(respostas_meteorologicas), str(erro),
            resumir_estado_fonte(respostas_meteorologicas, len(pontos)),
        )
        persistir_execucao_e_respostas_brutas(metadados, respostas_marinhas)
        persistir_respostas_meteorologicas_brutas(id_execucao, respostas_meteorologicas)
        raise


# Permite coletar por linha de comando em um contêiner ou ambiente virtual.
if __name__ == "__main__":
    # Exibe somente estado, UUID e total persistido na camada Tratada.
    logging.basicConfig(level=logging.INFO)
    resultado = executar_pipeline()
    print(f"Execução {resultado['id_execucao_previsao']}: {resultado['estado']}; {resultado['quantidade_tratada']} previsões tratadas")
