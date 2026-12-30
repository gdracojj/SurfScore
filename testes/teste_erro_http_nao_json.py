# Este módulo verifica que erros HTTP com corpo HTML mantêm status e corpo Brutos.

import unittest
from unittest.mock import Mock, patch

import requests

from codigo.coleta import cliente_maritimo, cliente_meteorologico


# Testa a captura de erro 429 HTML nos dois clientes que consultam a Open-Meteo.
class TesteErroHttpNaoJson(unittest.TestCase):
    # Garante que status HTTP e texto original sobrevivem à falha de decodificação JSON.
    def test_preserva_http_429_e_corpo_html_nas_duas_fontes(self) -> None:
        # Define corpo e cabeçalho representativos de uma resposta de limite de frequência.
        corpo_html = "<html><body>Too Many Requests</body></html>"
        resposta = Mock()
        resposta.status_code = 429
        resposta.text = corpo_html
        resposta.headers = {"Content-Type": "text/html; charset=utf-8"}
        resposta.json.side_effect = requests.exceptions.JSONDecodeError(
            "Expecting value",
            corpo_html,
            0,
        )
        clientes = (
            (cliente_maritimo, cliente_maritimo.consultar_previsao_maritima),
            (cliente_meteorologico, cliente_meteorologico.consultar_previsao_meteorologica),
        )

        # Executa um caso controlado por cliente sem espera de retentativa ou acesso à rede.
        for modulo, consultar in clientes:
            with self.subTest(cliente=modulo.__name__):
                with patch.object(modulo.requests, "get", return_value=resposta):
                    tentativas = consultar(
                        latitude=-23.0,
                        longitude=-43.0,
                        quantidade_tentativas=1,
                    )

                # Confirma que o coletor ainda consegue classificar e preservar o 429.
                self.assertEqual(len(tentativas), 1)
                numero_tentativa, status_http, _, payload = tentativas[0]
                self.assertEqual(numero_tentativa, 1)
                self.assertEqual(status_http, 429)
                self.assertEqual(
                    payload,
                    {
                        "tipo_payload": "nao_json",
                        "tipo_conteudo": "text/html; charset=utf-8",
                        "corpo_original_textual": corpo_html,
                    },
                )


# Permite executar esta verificação diretamente com o módulo unittest.
if __name__ == "__main__":
    # Executa a suíte deste arquivo quando chamado diretamente.
    unittest.main()
