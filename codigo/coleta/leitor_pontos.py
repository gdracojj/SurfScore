# Este módulo lê o cadastro de pontos e seleciona os que participam da coleta.

import json
from pathlib import Path
from typing import Any


# Carrega o cadastro JSON e devolve apenas os pontos marcados como ativos.
def carregar_pontos_ativos(caminho: Path | None = None) -> list[dict[str, Any]]:
    # Usa o caminho padrão do projeto quando nenhum caminho é informado.
    if caminho is None:
        caminho = Path(__file__).resolve().parents[2] / "configuracao" / "pontos.json"

    # Lê o arquivo de configuração preservando as chaves em português do projeto.
    with caminho.open("r", encoding="utf-8") as arquivo:
        cadastro = json.load(arquivo)

    # Mantém somente pontos cujo cadastro autoriza participação na coleta.
    return [ponto for ponto in cadastro["praias"] if ponto["ativo"]]
