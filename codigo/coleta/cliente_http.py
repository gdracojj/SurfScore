# Este módulo interpreta respostas HTTP sem descartar corpos que não sejam JSON.

from typing import Any

import requests


# Retorna JSON válido ou preserva corpo e tipo quando a resposta não é JSON.
def extrair_payload_http(resposta: requests.Response) -> Any:
    # Tenta desserializar respostas JSON das APIs normalmente.
    try:
        return resposta.json()
    except requests.exceptions.JSONDecodeError:
        # Guarda o texto original em envelope JSON compatível com a coluna Bruta.
        return {
            "tipo_payload": "nao_json",
            "tipo_conteudo": resposta.headers.get("Content-Type"),
            "corpo_original_textual": resposta.text,
        }
