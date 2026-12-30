# Este módulo alinha arrays horários da API em uma estrutura tabular.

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
            adicionais[chave_api] = linha[chave_api]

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
    return resultado.rename(columns=MAPEAMENTO_VARIAVEIS)


