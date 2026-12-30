# Este módulo cria e atualiza os metadados de uma rodada do pipeline.

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


# Agrupa em memória os campos destinados à tabela bruto_execucao_coleta.
@dataclass(slots=True)
class MetadadosExecucao:
    id_execucao_previsao: str
    iniciada_em: datetime
    finalizada_em: datetime | None
    estado: str
    estado_fonte_maritima: str
    estado_fonte_meteorologica: str | None
    quantidade_registros_recebidos: int
    mensagem_erro: str | None
    parametros_requisicao: dict[str, Any]


# Cria os metadados iniciais antes de chamar as fontes da rodada.
def criar_metadados_execucao(
    id_execucao_previsao: str,
    parametros_requisicao: dict[str, Any],
) -> MetadadosExecucao:
    # Registra o instante UTC sem fuso, conforme o tipo DATETIME do MySQL.
    iniciada_em = datetime.now(timezone.utc).replace(tzinfo=None)

    # Inicializa estados para a fonte marinha e deixa a fonte futura sem execução.
    return MetadadosExecucao(
        id_execucao_previsao=id_execucao_previsao,
        iniciada_em=iniciada_em,
        finalizada_em=None,
        estado="em_andamento",
        estado_fonte_maritima="pendente",
        estado_fonte_meteorologica=None,
        quantidade_registros_recebidos=0,
        mensagem_erro=None,
        parametros_requisicao=parametros_requisicao,
    )


# Finaliza os metadados com resultado e contagem observados pela coleta.
def finalizar_metadados_execucao(
    metadados: MetadadosExecucao,
    estado: str,
    estado_fonte_maritima: str,
    quantidade_registros_recebidos: int,
    mensagem_erro: str | None = None,
    estado_fonte_meteorologica: str | None = None,
) -> MetadadosExecucao:
    # Registra o instante UTC em que a rodada terminou.
    metadados.finalizada_em = datetime.now(timezone.utc).replace(tzinfo=None)

    # Atualiza o resultado geral e o resultado observado da fonte marinha.
    metadados.estado = estado
    metadados.estado_fonte_maritima = estado_fonte_maritima

    # Atualiza a fonte meteorológica quando a integração estiver disponível.
    metadados.estado_fonte_meteorologica = estado_fonte_meteorologica

    # Registra quantos corpos foram recebidos e a mensagem de erro agregada.
    metadados.quantidade_registros_recebidos = quantidade_registros_recebidos
    metadados.mensagem_erro = mensagem_erro

    # Devolve o mesmo objeto atualizado para persistência posterior.
    return metadados
