# Este módulo alinha arrays horários da API em uma estrutura tabular.

from math import isfinite
from numbers import Real
from typing import Any

import pandas as pd

# Mapeia variáveis marinhas principais para as colunas internas em português.
MAPEAMENTO_VARIAVEIS = {
    "time": "previsto_em",
    "wave_height": "altura_onda_m",
    "wave_direction": "direcao_onda_graus",
    "wave_period": "periodo_onda_s",
    "wind_wave_height": "altura_onda_de_vento_m",
    "swell_wave_height": "altura_ondulacao_m",
    "swell_wave_direction": "direcao_ondulacao_graus",
    "swell_wave_period": "periodo_ondulacao_s",
    "swell_wave_peak_period": "periodo_pico_ondulacao_s",
    "secondary_swell_wave_height": "altura_ondulacao_secundaria_m",
}

# Define chaves da API que serão agrupadas na coluna JSON de variáveis adicionais.
VARIAVEIS_MARINHAS_ADICIONAIS = (
    "wave_peak_period",
    "wind_wave_direction",
    "wind_wave_period",
    "secondary_swell_wave_direction",
    "secondary_swell_wave_period",
)

# Define limites físicos gerais sem aplicar critérios de qualidade para surfe.
LIMITES_VARIAVEIS_NUMERICAS = {
    "altura_onda_m": (0, None),
    "direcao_onda_graus": (0, 360),
    "periodo_onda_s": (0, None),
    "altura_onda_de_vento_m": (0, None),
    "altura_ondulacao_m": (0, None),
    "direcao_ondulacao_graus": (0, 360),
    "periodo_ondulacao_s": (0, None),
    "periodo_pico_ondulacao_s": (0, None),
    "altura_ondulacao_secundaria_m": (0, None),
    "wave_peak_period": (0, None),
    "wind_wave_direction": (0, 360),
    "wind_wave_period": (0, None),
    "secondary_swell_wave_direction": (0, 360),
    "secondary_swell_wave_period": (0, None),
}


# Converte uma resposta Bruta em linhas horárias sem renomear chaves da API.
def normalizar_series_horarias(resposta_bruta: dict[str, Any]) -> pd.DataFrame:
    # Obtém o payload original que foi lido da camada Bruta.
    payload = resposta_bruta["resposta_original_json"]

    # Constrói uma linha por elemento do array de horários e mantém as séries alinhadas.
    quadro = pd.DataFrame(payload["hourly"])

    # Anexa identificadores e horário de coleta para preservar proveniência em cada linha.
    quadro.insert(0, "coletado_em", resposta_bruta["coletado_em"])
    quadro.insert(0, "id_execucao_previsao", resposta_bruta["id_execucao_previsao"])
    quadro.insert(0, "id_ponto", resposta_bruta["id_ponto"])

    # Devolve a tabela horária com as chaves originais da API ainda disponíveis.
    return quadro


# Reúne variáveis marinhas extras presentes em uma linha sob suas chaves originais.
def extrair_variaveis_marinhas_adicionais(linha: pd.Series) -> dict[str, Any]:
    # Cria o objeto JSON apenas com campos adicionais retornados pela API.
    adicionais: dict[str, Any] = {}

    # Percorre o inventário de variáveis extras que não têm coluna tipada.
    for chave_api in VARIAVEIS_MARINHAS_ADICIONAIS:
        # Inclui o valor somente quando a variável veio na resposta horária.
        if chave_api in linha.index:
            valor = linha[chave_api]

            # Converte ausência tabular em nulo JSON sem inventar uma medida.
            if pd.isna(valor):
                valor = None

            adicionais[chave_api] = valor

    # Retorna as variáveis extras sem traduzir as chaves de origem.
    return adicionais


# Renomeia colunas principais e agrupa as variáveis marinhas adicionais em JSON.
def converter_para_colunas_internas(quadro: pd.DataFrame) -> pd.DataFrame:
    # Copia os dados para não alterar o DataFrame recebido pelo chamador.
    resultado = quadro.copy()

    # Cria um objeto adicional por linha para guardar as chaves sem coluna própria.
    resultado["variaveis_adicionais"] = resultado.apply(extrair_variaveis_marinhas_adicionais, axis=1)

    # Remove da tabela tabular as variáveis movidas para o objeto JSON adicional.
    colunas_adicionais_presentes = [
        chave_api
        for chave_api in VARIAVEIS_MARINHAS_ADICIONAIS
        if chave_api in resultado.columns
    ]
    resultado = resultado.drop(columns=colunas_adicionais_presentes)

    # Devolve todas as medidas tipadas com nomes internos em português.
    resultado = resultado.rename(columns=MAPEAMENTO_VARIAVEIS)

    # Garante colunas tipadas ausentes como nulos para manter esquema consistente entre respostas.
    colunas_tratadas = [
        "altura_onda_m",
        "direcao_onda_graus",
        "periodo_onda_s",
        "altura_onda_de_vento_m",
        "altura_ondulacao_m",
        "direcao_ondulacao_graus",
        "periodo_ondulacao_s",
        "periodo_pico_ondulacao_s",
        "altura_ondulacao_secundaria_m",
    ]
    for coluna in colunas_tratadas:
        # Adiciona a coluna somente quando a API não a incluiu nesta resposta.
        if coluna not in resultado.columns:
            resultado[coluna] = None

    # Substitui NaN e NaT por None para persistência SQL, preservando ausências como nulos.
    resultado = resultado.astype(object).where(pd.notna(resultado), None)

    # Devolve as colunas internas sem preencher lacunas com valores estimados.
    return resultado


# Padroniza horários em UTC e mantém unidades marinhas métricas nas colunas.
def padronizar_timestamps_e_unidades(quadro: pd.DataFrame) -> pd.DataFrame:
    # Copia o DataFrame para manter imutável o resultado da etapa anterior.
    resultado = quadro.copy()

    # Interpreta horários sem fuso como UTC e converte horários com fuso para UTC.
    resultado["previsto_em"] = pd.to_datetime(resultado["previsto_em"], utc=True)
    resultado["coletado_em"] = pd.to_datetime(resultado["coletado_em"], utc=True)

    # Devolve medidas nas unidades métricas já solicitadas explicitamente à API.
    return resultado


# Identifica tipos e intervalos inválidos sem remover ou alterar linhas do quadro.
def validar_tipos_e_intervalos(quadro: pd.DataFrame) -> list[dict[str, Any]]:
    # Acumula uma ocorrência por valor inválido para permitir registro posterior de qualidade.
    inconsistencias: list[dict[str, Any]] = []

    # Confere se os horários obrigatórios podem ser interpretados como timestamps.
    for coluna in ("previsto_em", "coletado_em"):
        # Registra o campo obrigatório ausente e passa ao próximo timestamp.
        if coluna not in quadro.columns:
            inconsistencias.append(
                {"indice_linha": None, "coluna": coluna, "valor": None, "motivo": "coluna_obrigatoria_ausente"}
            )
            continue

        # Percorre índices e valores sem substituir o conteúdo original.
        for indice, valor in quadro[coluna].items():
            try:
                # Converte apenas para validação; o valor armazenado no quadro não é alterado.
                horario = pd.Timestamp(valor)
                horario_invalido = pd.isna(horario)
            except (TypeError, ValueError, OverflowError):
                # Marca valores que não podem ser interpretados como horário.
                horario_invalido = True

            # Registra timestamp ausente ou malformado como inconsistência.
            if horario_invalido:
                inconsistencias.append(
                    {"indice_linha": indice, "coluna": coluna, "valor": valor, "motivo": "timestamp_invalido"}
                )

    # Valida medidas internas e adicionais conforme seus intervalos físicos gerais.
    for indice, linha in quadro.iterrows():
        # Verifica cada coluna tipada declarada no inventário de limites.
        for coluna, (limite_minimo, limite_maximo) in LIMITES_VARIAVEIS_NUMERICAS.items():
            # Obtém a medida de uma coluna interna ou do JSON adicional, quando disponível.
            if coluna in linha.index:
                valor = linha[coluna]
            elif "variaveis_adicionais" in linha.index and isinstance(linha["variaveis_adicionais"], dict):
                # Lê o valor extra mantendo a chave original da API.
                valor = linha["variaveis_adicionais"].get(coluna)
            else:
                # Ausência de variável é permitida e será preservada como nulo.
                continue

            # Pula valores ausentes, que são válidos conforme o contrato da camada Tratada.
            if pd.isna(valor):
                continue

            # Rejeita booleanos e valores que não sejam números reais finitos.
            if isinstance(valor, bool) or not isinstance(valor, Real) or not isfinite(float(valor)):
                inconsistencias.append(
                    {"indice_linha": indice, "coluna": coluna, "valor": valor, "motivo": "tipo_numerico_invalido"}
                )
                continue

            # Registra valores fora dos limites físicos gerais configurados.
            if valor < limite_minimo or (limite_maximo is not None and valor > limite_maximo):
                inconsistencias.append(
                    {"indice_linha": indice, "coluna": coluna, "valor": valor, "motivo": "valor_fora_do_intervalo"}
                )

    # Devolve as ocorrências para a etapa de persistência e qualidade.
    return inconsistencias


# Remove cópias idênticas e impede chaves de previsão com valores conflitantes.
def remover_duplicidades_de_previsoes(quadro: pd.DataFrame) -> pd.DataFrame:
    # Define o grão aprovado para uma previsão da camada Tratada.
    chaves_grao = ("id_ponto", "previsto_em", "id_execucao_previsao")

    # Exige todas as colunas que identificam unicamente uma previsão.
    colunas_ausentes = [coluna for coluna in chaves_grao if coluna not in quadro.columns]
    if colunas_ausentes:
        # Interrompe a transformação se a chave de grão estiver incompleta.
        raise ValueError(f"Colunas obrigatórias ausentes para unicidade: {colunas_ausentes}")

    # Detecta todas as linhas que compartilham a chave de grão.
    mascara_duplicadas = quadro.duplicated(subset=list(chaves_grao), keep=False)

    # Verifica se as repetições representam exatamente o mesmo conteúdo.
    if mascara_duplicadas.any():
        # Agrupa as linhas repetidas para comparar seus valores completos.
        for _, grupo in quadro.loc[mascara_duplicadas].groupby(list(chaves_grao), dropna=False, sort=False):
            # Mantém a primeira linha como referência para a comparação do grupo.
            referencia = grupo.iloc[[0]].reset_index(drop=True)

            # Rejeita valores conflitantes para impedir escolha silenciosa de uma previsão.
            if any(
                not referencia.equals(grupo.iloc[[posicao]].reset_index(drop=True))
                for posicao in range(1, len(grupo))
            ):
                # Informa que a mesma chave de previsão contém conteúdos diferentes.
                raise ValueError("Chave de previsão duplicada com valores conflitantes")

    # Retém uma cópia de cada chave sem reordenar as previsões.
    return quadro.drop_duplicates(subset=list(chaves_grao), keep="first").copy()
