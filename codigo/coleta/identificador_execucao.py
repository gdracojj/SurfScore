# Este módulo cria o identificador compartilhado por todas as fontes de uma rodada.

from uuid import UUID, uuid4


# Gera uma UUID v4 em formato textual para identificar uma rodada do pipeline.
def gerar_id_execucao_previsao() -> str:
    # Converte a UUID padrão em texto para compatibilidade com CHAR(36) no MySQL.
    identificador: UUID = uuid4()
    return str(identificador)
