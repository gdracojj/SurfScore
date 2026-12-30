# Este módulo calcula notas candidatas de surfe com os parâmetros aprovados.

from decimal import Decimal
from math import isfinite
from numbers import Real
from typing import Any, Mapping

import pandas as pd

# Declara pesos aprovados por componente; a soma deve permanecer em 100.
PESOS_COMPONENTES = {
    "altura_onda_m": 25,
    "altura_ondulacao_m": 15,
    "periodo_ondulacao_s": 15,
    "direcao_ondulacao_graus": 15,
    "velocidade_vento_10m_kmh": 15,
    "direcao_vento_10m_graus": 15,
}

# Converte orientações cardeais cadastradas em graus a partir do norte.
GRAUS_ORIENTACAO_COSTEIRA = {
    "N": 0.0,
    "NE": 45.0,
    "E": 90.0,
    "SE": 135.0,
    "S": 180.0,
    "SW": 225.0,
    "W": 270.0,
    "NW": 315.0,
}

# Nome da coluna que recebe a nota calculada na escala aprovada.
COLUNA_NOTA_SURFE = "nota_surfe_0_10"


# Converte dado numérico em float e distingue ausência de valor inválido.
def _converter_medida(valor: Any, nome_campo: str) -> float | None:
    # Mantém ausência explícita como nota indisponível.
    if valor is None or pd.isna(valor):
        return None

    # Rejeita booleanos e valores que não sejam escalares numéricos.
    if isinstance(valor, bool) or not isinstance(valor, (Real, Decimal)):
        raise ValueError(f"Medida numérica inválida em {nome_campo}: {valor!r}")

    # Converte o número para float depois de confirmar finitude.
    medida = float(valor)
    if not isfinite(medida):
        raise ValueError(f"Medida não finita em {nome_campo}: {valor!r}")

    # Devolve medida validada sem arredondamento.
    return medida


# Calcula distância angular mínima entre dois rumos em graus.
def _distancia_angular(primeiro_grau: float, segundo_grau: float) -> float:
    # Normaliza a diferença ao menor arco entre 0 e 180 graus.
    return abs((primeiro_grau - segundo_grau + 180.0) % 360.0 - 180.0)


# Converte altura em nota parcial usando as faixas candidatas aprovadas.
def _nota_altura(altura_m: float) -> float:
    # Rejeita alturas fisicamente negativas em vez de mascarar a inconsistência.
    if altura_m < 0:
        raise ValueError("Altura de onda não pode ser negativa")

    # Atribui zero às faixas fora do intervalo aprovado.
    if altura_m < 0.3 or altura_m > 2.5:
        return 0.0

    # Interpola de zero até dez na faixa ascendente.
    if altura_m < 0.8:
        return (altura_m - 0.3) / 0.5 * 10.0

    # Mantém nota dez na faixa candidata ideal.
    if altura_m <= 1.5:
        return 10.0

    # Interpola de dez até zero na faixa descendente.
    return (2.5 - altura_m) / 1.0 * 10.0


# Converte período em nota parcial usando as faixas aprovadas.
def _nota_periodo(periodo_s: float) -> float:
    # Rejeita período fisicamente negativo em vez de ocultar a inconsistência.
    if periodo_s < 0:
        raise ValueError("Período de onda não pode ser negativo")

    # Atribui zero fora do intervalo candidato.
    if periodo_s < 6.0 or periodo_s > 18.0:
        return 0.0

    # Interpola de zero até dez antes da faixa ideal.
    if periodo_s < 8.0:
        return (periodo_s - 6.0) / 2.0 * 10.0

    # Mantém nota dez na faixa candidata ideal.
    if periodo_s <= 14.0:
        return 10.0

    # Interpola de dez até zero depois da faixa ideal.
    return (18.0 - periodo_s) / 4.0 * 10.0


# Converte velocidade do vento em nota parcial.
def _nota_velocidade_vento(velocidade_kmh: float) -> float:
    # Rejeita velocidade fisicamente negativa.
    if velocidade_kmh < 0:
        raise ValueError("Velocidade do vento não pode ser negativa")

    # Mantém nota dez até o limite aprovado.
    if velocidade_kmh <= 10.0:
        return 10.0

    # Atribui zero a partir do limite superior aprovado.
    if velocidade_kmh >= 25.0:
        return 0.0

    # Degrada linearmente a nota entre os dois limites aprovados.
    return (25.0 - velocidade_kmh) / 15.0 * 10.0


# Obtém orientação costeira em graus a partir do cadastro S/SE ou equivalente.
def _converter_orientacao_costeira(orientacao_costeira: str | float | int | None) -> float | None:
    # Mantém orientação ausente como entrada indisponível.
    if orientacao_costeira is None or pd.isna(orientacao_costeira):
        return None

    # Converte rumo numérico respeitando o círculo de 0 a 360 graus.
    if isinstance(orientacao_costeira, (Real, Decimal)) and not isinstance(orientacao_costeira, bool):
        orientacao = float(orientacao_costeira)
        if not isfinite(orientacao) or orientacao < 0 or orientacao > 360:
            raise ValueError("Orientação costeira em graus fora do intervalo de 0 a 360")
        return orientacao % 360.0

    # Normaliza texto cardeal para consultar o mapa de orientações conhecidas.
    orientacao_textual = str(orientacao_costeira).strip().upper()
    if orientacao_textual not in GRAUS_ORIENTACAO_COSTEIRA:
        raise ValueError(f"Orientação costeira não reconhecida: {orientacao_costeira!r}")

    # Devolve o ângulo cardeal correspondente à praia.
    return GRAUS_ORIENTACAO_COSTEIRA[orientacao_textual]


# Calcula uma nota de 0 a 10 para uma previsão e sua orientação costeira.
def calcular_nota_surfe(
    previsao: Mapping[str, Any],
    orientacao_costeira: str | float | int | None,
) -> float | None:
    # Converte as seis entradas necessárias, preservando qualquer ausência.
    medidas = {
        campo: _converter_medida(previsao.get(campo), campo)
        for campo in PESOS_COMPONENTES
    }
    orientacao_graus = _converter_orientacao_costeira(orientacao_costeira)

    # Deixa nota nula quando faltar qualquer medida ou orientação necessária.
    if any(valor is None for valor in medidas.values()) or orientacao_graus is None:
        return None

    # Asserções de tipo seguem a validação de ausência acima.
    altura_total = medidas["altura_onda_m"]
    altura_ondulacao = medidas["altura_ondulacao_m"]
    periodo_ondulacao = medidas["periodo_ondulacao_s"]
    direcao_ondulacao = medidas["direcao_ondulacao_graus"]
    velocidade_vento = medidas["velocidade_vento_10m_kmh"]
    direcao_vento = medidas["direcao_vento_10m_graus"]

    # Rejeita direções fora do intervalo angular definido pela API.
    for nome_campo, direcao in (
        ("direcao_ondulacao_graus", direcao_ondulacao),
        ("direcao_vento_10m_graus", direcao_vento),
    ):
        # Interrompe a nota quando uma direção angular é inválida.
        if direcao < 0 or direcao > 360:
            raise ValueError(f"Direção fora do intervalo de 0 a 360 em {nome_campo}")

    # Calcula nota de swell pela distância angular circular à orientação da praia.
    distancia_swell = _distancia_angular(direcao_ondulacao, orientacao_graus)
    if distancia_swell <= 45.0:
        nota_direcao_swell = 10.0
    elif distancia_swell >= 90.0:
        nota_direcao_swell = 0.0
    else:
        nota_direcao_swell = (90.0 - distancia_swell) / 45.0 * 10.0

    # Calcula nota de vento pela proximidade linear ao rumo offshore.
    rumo_offshore = (orientacao_graus + 180.0) % 360.0
    distancia_vento_offshore = _distancia_angular(direcao_vento, rumo_offshore)
    nota_direcao_vento = (180.0 - distancia_vento_offshore) / 180.0 * 10.0

    # Calcula notas parciais aprovadas para todas as dimensões.
    notas_parciais = {
        "altura_onda_m": _nota_altura(altura_total),
        "altura_ondulacao_m": _nota_altura(altura_ondulacao),
        "periodo_ondulacao_s": _nota_periodo(periodo_ondulacao),
        "direcao_ondulacao_graus": nota_direcao_swell,
        "velocidade_vento_10m_kmh": _nota_velocidade_vento(velocidade_vento),
        "direcao_vento_10m_graus": nota_direcao_vento,
    }

    # Produz zero para mar flat com altura total disponível, conforme a regra aprovada.
    if altura_total < 0.3:
        return 0.0

    # Soma pesos percentuais e mantém a saída na escala de zero a dez.
    nota_final = sum(
        notas_parciais[campo] * peso
        for campo, peso in PESOS_COMPONENTES.items()
    ) / 100.0

    # Arredonda a nota apresentada a duas casas decimais.
    return round(nota_final, 2)


# Acrescenta a nota a cada linha usando orientações indexadas pelo ponto.
def adicionar_notas_surfe(
    previsoes: pd.DataFrame,
    orientacoes_por_ponto: Mapping[str, str | float],
) -> pd.DataFrame:
    # Exige identificador de ponto para buscar a orientação costeira.
    if "id_ponto" not in previsoes.columns:
        # Impede cálculo sem vínculo com cadastro geográfico.
        raise ValueError("A coluna id_ponto é obrigatória para calcular notas")

    # Copia o quadro para não alterar os dados recebidos.
    resultado = previsoes.copy()

    # Calcula nota por linha sem usar um valor padrão para orientação ausente.
    resultado[COLUNA_NOTA_SURFE] = [
        calcular_nota_surfe(
            linha,
            orientacoes_por_ponto.get(linha["id_ponto"]),
        )
        for linha in resultado.to_dict(orient="records")
    ]

    # Devolve previsões com nota parcial final aprovada.
    return resultado
