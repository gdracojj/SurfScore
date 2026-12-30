# Este módulo resume ausências e inconsistências das previsões marinhas tratadas.

from typing import Any

import pandas as pd

from codigo.transformacao.normalizador_maritimo import (
    LIMITES_VARIAVEIS_NUMERICAS,
    validar_tipos_e_intervalos,
)

# Lista identificadores e horários que precisam estar presentes em cada previsão.
COLUNAS_OBRIGATORIAS = ("id_ponto", "id_execucao_previsao", "previsto_em", "coletado_em")


# Conta valores ausentes nas variáveis marinhas tipadas e adicionais.
def _contar_ausencias_marinhas(quadro: pd.DataFrame) -> dict[str, int]:
    # Prepara contagens por nome de coluna ou chave externa da API.
    contagens: dict[str, int] = {}

    # Percorre todas as variáveis marinhas que têm limites físicos registrados.
    for nome_variavel in LIMITES_VARIAVEIS_NUMERICAS:
        # Conta ausências na coluna interna quando a variável foi normalizada.
        if nome_variavel in quadro.columns:
            contagens[nome_variavel] = int(quadro[nome_variavel].isna().sum())
        # Conta ausência de chave ou de valor nulo para variáveis adicionais JSON.
        elif "variaveis_adicionais" in quadro.columns:
            contagens[nome_variavel] = sum(
                1
                for adicionais in quadro["variaveis_adicionais"]
                if not isinstance(adicionais, dict) or pd.isna(adicionais.get(nome_variavel))
            )
        # Marca todos os horários como ausentes quando falta a coluna da variável.
        else:
            contagens[nome_variavel] = len(quadro)

    # Retorna as quantidades sem aplicar limite de aceitabilidade.
    return contagens


# Gera um relatório de qualidade sem corrigir ou remover previsões.
def verificar_qualidade_previsoes(quadro: pd.DataFrame) -> dict[str, Any]:
    # Inicia com inconsistências de tipos, timestamps e medidas físicas.
    inconsistencias = validar_tipos_e_intervalos(quadro)

    # Registra ausência de identificadores que formam a proveniência da previsão.
    for coluna in ("id_ponto", "id_execucao_previsao"):
        # Reporta a coluna inteira quando ela não está no quadro.
        if coluna not in quadro.columns:
            inconsistencias.append(
                {"indice_linha": None, "coluna": coluna, "valor": None, "motivo": "coluna_obrigatoria_ausente"}
            )
            continue

        # Percorre identificadores ausentes sem alterar os registros recebidos.
        for indice, valor in quadro[coluna].items():
            # Registra ausência individual de identificador.
            if pd.isna(valor):
                inconsistencias.append(
                    {"indice_linha": indice, "coluna": coluna, "valor": valor, "motivo": "identificador_ausente"}
                )

    # Identifica registros repetidos no grão aprovado para previsões tratadas.
    chaves_grao = ("id_ponto", "previsto_em", "id_execucao_previsao")
    if all(coluna in quadro.columns for coluna in chaves_grao):
        # Seleciona todas as linhas de chaves que aparecem mais de uma vez.
        repeticoes = quadro.duplicated(subset=list(chaves_grao), keep=False)

        # Registra cada repetição para que a persistência possa impedir sua gravação.
        for indice in quadro.index[repeticoes]:
            # Monta os componentes da chave sem copiar medidas da previsão.
            chave = {coluna: quadro.at[indice, coluna] for coluna in chaves_grao}
            inconsistencias.append(
                {"indice_linha": indice, "coluna": "chave_grao", "valor": chave, "motivo": "previsao_duplicada"}
            )

    # Resume estado e contagens, preservando todas as ocorrências no relatório.
    return {
        "quantidade_linhas": len(quadro),
        "quantidade_inconsistencias": len(inconsistencias),
        "quantidade_ausencias_por_variavel": _contar_ausencias_marinhas(quadro),
        "estado": "com_inconsistencias" if inconsistencias else "sem_inconsistencias",
        "inconsistencias": inconsistencias,
    }
