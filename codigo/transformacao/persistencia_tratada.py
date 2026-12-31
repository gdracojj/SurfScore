# Este módulo grava previsões marinhas normalizadas na camada Tratada.

import json
from typing import Any

import pandas as pd

from codigo.transformacao.normalizador_maritimo import remover_duplicidades_de_previsoes
from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql

# Lista campos SQL na mesma ordem das tuplas enviadas ao MySQL.
COLUNAS_PERSISTENCIA = (
    "id_ponto",
    "id_execucao_previsao",
    "previsto_em",
    "coletado_em",
    "altura_onda_m",
    "direcao_onda_graus",
    "periodo_onda_s",
    "altura_ondulacao_m",
    "direcao_ondulacao_graus",
    "periodo_ondulacao_s",
    "periodo_pico_ondulacao_s",
    "altura_ondulacao_secundaria_m",
    "altura_onda_de_vento_m",
    "velocidade_vento_10m_kmh",
    "direcao_vento_10m_graus",
    "rajadas_vento_10m_kmh",
    "temperatura_2m_c",
    "precipitacao_mm",
    "variaveis_adicionais",
)


# Converte um valor tabular ausente para NULL SQL sem alterar medidas presentes.
def _normalizar_valor_sql(valor: Any) -> Any:
    # Devolve None para valores ausentes representados por Pandas.
    if pd.isna(valor):
        return None

    # Converte escalares NumPy em tipos Python aceitos pelo conector MySQL.
    if hasattr(valor, "item"):
        return valor.item()

    # Mantém valores Python já compatíveis com o conector.
    return valor


# Converte escalares NumPy embutidos em variáveis adicionais para JSON nativo.
def _converter_escalar_json(valor: Any) -> Any:
    # Retorna o escalar Python equivalente quando o valor é um escalar NumPy.
    if hasattr(valor, "item"):
        return valor.item()

    # Sinaliza tipos não serializáveis para que a transação não grave payload truncado.
    raise TypeError(f"Tipo não serializável em variaveis_adicionais: {type(valor).__name__}")


# Converte timestamps para DATETIME sem fuso, com instante expresso em UTC.
def _converter_timestamp_mysql(valor: Any) -> Any:
    # Interpreta o timestamp e associa UTC quando a origem não contém fuso.
    horario = pd.Timestamp(valor)
    if horario.tzinfo is None:
        horario = horario.tz_localize("UTC")

    # Retorna datetime sem fuso porque a coluna MySQL DATETIME não guarda timezone.
    return horario.tz_convert("UTC").tz_localize(None).to_pydatetime()


# Constrói os parâmetros de uma previsão, incluindo variáveis adicionais em JSON.
def _montar_parametros_previsao(registro: dict[str, Any]) -> tuple[Any, ...]:
    # Prepara os valores na ordem fixa definida para o comando SQL.
    parametros: list[Any] = []
    for coluna in COLUNAS_PERSISTENCIA:
        # Serializa o objeto JSON adicional preservando nomes externos da API.
        if coluna == "variaveis_adicionais":
            adicionais = registro.get(coluna)
            # Preserva campo adicional nulo e valida objeto antes de serializar.
            if adicionais is None:
                valor = None
            elif isinstance(adicionais, dict):
                # Converte escalares NumPy sem traduzir ou renomear chaves externas.
                valor = json.dumps(
                    adicionais,
                    ensure_ascii=False,
                    allow_nan=False,
                    default=_converter_escalar_json,
                )
            else:
                # Rejeita formato diferente de objeto JSON para variáveis adicionais.
                raise ValueError("variaveis_adicionais deve ser um objeto JSON ou None")
        # Normaliza os dois horários para DATETIME em UTC.
        elif coluna in ("previsto_em", "coletado_em"):
            valor = _converter_timestamp_mysql(registro[coluna])
        # Mantém nulos e medidas sem aplicar arredondamento ou transformação adicional.
        else:
            valor = _normalizar_valor_sql(registro.get(coluna))

        parametros.append(valor)

    # Retorna tupla pronta para consulta parametrizada.
    return tuple(parametros)


# Persiste previsões de forma idempotente e retorna linhas novas aceitas pelo MySQL.
def persistir_previsoes_maritimas(quadro: pd.DataFrame) -> int:
    # Confere as chaves e horários indispensáveis antes de abrir a conexão.
    colunas_obrigatorias = ("id_ponto", "id_execucao_previsao", "previsto_em", "coletado_em")
    colunas_ausentes = [coluna for coluna in colunas_obrigatorias if coluna not in quadro.columns]
    if colunas_ausentes:
        # Impede inserção de registros sem proveniência ou grão completo.
        raise ValueError(f"Colunas obrigatórias ausentes para persistência: {colunas_ausentes}")

    # Remove repetições idênticas e bloqueia conflitos no grão da previsão.
    previsoes = remover_duplicidades_de_previsoes(quadro)

    # Evita conexão e transação quando não há previsões para gravar.
    if previsoes.empty:
        return 0

    # Monta uma inserção parametrizada que não altera previsões já existentes.
    colunas_sql = ", ".join(COLUNAS_PERSISTENCIA)
    marcadores_sql = ", ".join("%s" for _ in COLUNAS_PERSISTENCIA)
    comando_sql = f"""
        INSERT INTO tratado_previsao_maritima ({colunas_sql})
        VALUES ({marcadores_sql})
        ON DUPLICATE KEY UPDATE id_previsao = id_previsao
    """
    parametros = [
        _montar_parametros_previsao(registro)
        for registro in previsoes.to_dict(orient="records")
    ]

    # Abre conexão somente depois de validar e preparar o lote inteiro.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor()
    try:
        # Executa o lote sem interpolar valores na instrução SQL.
        cursor.executemany(comando_sql, parametros)
        conexao.commit()

        # Informa quantas linhas foram inseridas sem contar conflitos ignorados.
        return max(cursor.rowcount, 0)
    except Exception:
        # Desfaz a transação inteira se alguma linha não puder ser persistida.
        conexao.rollback()
        raise
    finally:
        # Fecha cursor e conexão em sucesso ou falha.
        cursor.close()
        conexao.close()
