"""
database.py
------------
Responsável por criar e gerenciar a conexão com o banco de dados SQLite.

Segue o padrão de camadas usado em engenharia de dados:
  - camada RAW: dados exatamente como vieram da API (sem tratamento)
  - camada TRATADA: dados limpos, tipados e prontos para consumo (dashboard/API)
"""

import sqlite3
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", "dados/bacen.db")


def get_connection():
    """Abre e retorna uma conexão com o banco SQLite.
    Garante que a pasta do banco exista antes de conectar.
    """
    pasta = os.path.dirname(DATABASE_PATH)
    if pasta and not os.path.exists(pasta):
        os.makedirs(pasta, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row  # permite acessar colunas pelo nome
    return conn


def criar_tabelas():
    """Cria as tabelas do projeto caso ainda não existam."""
    conn = get_connection()
    cursor = conn.cursor()

    # Camada RAW: guarda o retorno bruto da API, sem alterações.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS serie_raw (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            serie_nome TEXT NOT NULL,
            data_referencia TEXT NOT NULL,
            valor_raw TEXT NOT NULL,
            coletado_em TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(serie_nome, data_referencia)
        )
    """)

    # Camada TRATADA: dados já limpos e com métricas calculadas.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS serie_tratada (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            serie_nome TEXT NOT NULL,
            data_referencia TEXT NOT NULL,
            valor REAL NOT NULL,
            variacao_diaria REAL,
            media_movel_7d REAL,
            media_movel_30d REAL,
            atualizado_em TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(serie_nome, data_referencia)
        )
    """)

    # Tabela de controle: guarda a última execução do pipeline.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_execucoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            executado_em TEXT NOT NULL DEFAULT (datetime('now')),
            status TEXT NOT NULL,
            registros_processados INTEGER,
            mensagem TEXT
        )
    """)

    # Tabela de usuários: guarda quem "entrou" pela tela de login.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            criado_em TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()
    print(f"[database] Tabelas prontas em '{DATABASE_PATH}'.")


if __name__ == "__main__":
    # Rodar este arquivo diretamente cria o banco e as tabelas:
    # python database.py
    criar_tabelas()
