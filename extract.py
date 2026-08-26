"""
extract.py
-----------
Camada de EXTRAÇÃO do pipeline.

Busca a série histórica na API pública do Banco Central (SGS) e salva
o retorno bruto na tabela `serie_raw`, sem nenhum tratamento.

API do Bacen (não precisa de chave/autenticação):
https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json
"""

import os
import json
import requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

from database import get_connection, criar_tabelas

load_dotenv()

SERIE_CODIGO = os.getenv("SERIE_CODIGO", "1")
SERIE_NOME = os.getenv("SERIE_NOME", "dolar")

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"


def buscar_serie(dias: int = 90) -> list[dict]:
    """Busca os últimos `dias` dias da série configurada na API do Bacen.

    Retorna uma lista de dicts no formato: [{"data": "14/08/2026", "valor": "5.4321"}, ...]
    """
    data_final = datetime.now()
    data_inicial = data_final - timedelta(days=dias)

    params = {
        "formato": "json",
        "dataInicial": data_inicial.strftime("%d/%m/%Y"),
        "dataFinal": data_final.strftime("%d/%m/%Y"),
    }

    url = BASE_URL.format(codigo=SERIE_CODIGO)
    resposta = requests.get(url, params=params, timeout=30)
    resposta.raise_for_status()

    return resposta.json()


def salvar_raw(registros: list[dict]) -> int:
    """Salva os registros brutos na tabela serie_raw.
    Usa INSERT OR IGNORE para não duplicar dados já coletados (idempotência).
    Retorna a quantidade de registros novos inseridos.
    """
    conn = get_connection()
    cursor = conn.cursor()
    novos = 0

    for registro in registros:
        # registro vem como {"data": "dd/mm/aaaa", "valor": "1234.56"}
        cursor.execute("""
            INSERT OR IGNORE INTO serie_raw (serie_nome, data_referencia, valor_raw)
            VALUES (?, ?, ?)
        """, (SERIE_NOME, registro["data"], json.dumps(registro)))
        novos += cursor.rowcount

    conn.commit()
    conn.close()
    return novos


def executar_extracao(dias: int = 90) -> int:
    """Função principal da etapa de extração. Retorna qtd. de registros novos."""
    print(f"[extract] Buscando série '{SERIE_NOME}' (código {SERIE_CODIGO}) - últimos {dias} dias...")
    registros = buscar_serie(dias=dias)
    print(f"[extract] {len(registros)} registros recebidos da API.")

    novos = salvar_raw(registros)
    print(f"[extract] {novos} registros novos salvos na camada RAW.")
    return novos


if __name__ == "__main__":
    # Rodar este arquivo diretamente executa só a extração:
    # python extract.py
    criar_tabelas()
    executar_extracao(dias=90)
