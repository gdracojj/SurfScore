# Este módulo abre conexões MySQL com credenciais fornecidas pelo ambiente.

import os

import mysql.connector
from mysql.connector.connection import MySQLConnection


# Abre uma conexão MySQL sem armazenar credenciais no código ou no repositório.
def abrir_conexao_mysql() -> MySQLConnection:
    # Lê credenciais privadas e valores locais padrão para host, porta e banco.
    usuario = os.getenv("MYSQL_USER")
    senha = os.getenv("MYSQL_PASSWORD")

    # Exige credenciais explícitas antes de tentar abrir a conexão.
    if not usuario or not senha:
        raise ValueError("Defina MYSQL_USER e MYSQL_PASSWORD no ambiente")

    # Abre a conexão com o banco SurfScore configurável pelo ambiente.
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "surfscore"),
        user=usuario,
        password=senha,
    )
