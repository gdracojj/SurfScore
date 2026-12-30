# Este módulo alinha arrays horários da API em uma estrutura tabular.

from typing import Any

import pandas as pd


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
