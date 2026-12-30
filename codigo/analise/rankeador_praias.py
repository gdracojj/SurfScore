# Este módulo ordena notas de surfe por horário e execução de previsão.

import pandas as pd

# Define as chaves que separam rankings de horários e execuções diferentes.
CHAVES_RANKING = ("id_execucao_previsao", "previsto_em")

# Define a coluna de nota e a posição atribuída no ranking por horário.
COLUNA_NOTA = "nota_surfe_0_10"
COLUNA_POSICAO = "posicao_ranking"


# Converte uma posição numérica em inteiro e mantém ausência como None.
def _converter_posicao(posicao: float | None) -> int | None:
    # Retorna None quando a nota não participa do ranking.
    if pd.isna(posicao):
        return None

    # Converte posição existente para inteiro sem alterar empates.
    return int(posicao)


# Gera ranking denso, preservando empates e notas ausentes.
def rankear_praias_por_horario(previsoes: pd.DataFrame) -> pd.DataFrame:
    # Exige ponto, chave de execução, horário previsto e nota calculada.
    colunas_obrigatorias = (*CHAVES_RANKING, "id_ponto", COLUNA_NOTA)
    colunas_ausentes = [coluna for coluna in colunas_obrigatorias if coluna not in previsoes.columns]
    if colunas_ausentes:
        # Interrompe ranking quando falta chave ou nota necessária.
        raise ValueError(f"Colunas obrigatórias ausentes para ranking: {colunas_ausentes}")

    # Copia dados para não alterar o quadro de previsões recebido.
    resultado = previsoes.copy()

    # Valida notas existentes dentro do intervalo aprovado de zero a dez.
    notas_presentes = resultado[COLUNA_NOTA].dropna()
    notas_invalidas = notas_presentes[(notas_presentes < 0) | (notas_presentes > 10)]
    if not notas_invalidas.empty:
        # Rejeita notas fora da escala em vez de limitar os valores silenciosamente.
        raise ValueError("O ranking só aceita notas entre 0 e 10")

    # Exige uma única linha por praia, horário previsto e execução.
    chave_com_ponto = [*CHAVES_RANKING, "id_ponto"]
    duplicadas = resultado.duplicated(subset=chave_com_ponto, keep=False)
    if duplicadas.any():
        # Impede posições ambíguas quando a mesma praia se repete no mesmo ranking.
        raise ValueError("Há mais de uma nota para a mesma praia, horário e execução")

    # Calcula posição densa em cada horário e execução, ignorando notas nulas.
    resultado[COLUNA_POSICAO] = (
        resultado.groupby(list(CHAVES_RANKING), dropna=False)[COLUNA_NOTA]
        .rank(method="dense", ascending=False, na_option="keep")
    )

    # Converte posições numéricas para inteiros e mantém ausência como None.
    resultado[COLUNA_POSICAO] = resultado[COLUNA_POSICAO].map(_converter_posicao)

    # Ordena por execução, horário, nota decrescente e identificador estável da praia.
    resultado = resultado.sort_values(
        [*CHAVES_RANKING, COLUNA_NOTA, "id_ponto"],
        ascending=[True, True, False, True],
        na_position="last",
        kind="mergesort",
    )

    # Devolve previsões ordenadas sem descartar execuções ou horários anteriores.
    return resultado
