
import os
import json
import pandas as pd
from dotenv import load_dotenv

from database import get_connection, criar_tabelas

load_dotenv()

SERIE_NOME = os.getenv("SERIE_NOME", "dolar")


def carregar_raw_como_dataframe() -> pd.DataFrame:
    """Lê a tabela serie_raw e devolve um DataFrame limpo e ordenado por data."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT data_referencia, valor_raw
        FROM serie_raw
        WHERE serie_nome = ?
    """, (SERIE_NOME,))
    linhas = cursor.fetchall()
    conn.close()

    registros = []
    for linha in linhas:
        bruto = json.loads(linha["valor_raw"])
        registros.append({
            "data_referencia": bruto["data"],
            "valor": bruto["valor"],
        })

    df = pd.DataFrame(registros)
    if df.empty:
        return df

    # Tratamento de tipos
    df["data_referencia"] = pd.to_datetime(df["data_referencia"], format="%d/%m/%Y")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    # Remove linhas sem valor válido e duplicatas, ordena por data
    df = df.dropna(subset=["valor"])
    df = df.drop_duplicates(subset=["data_referencia"])
    df = df.sort_values("data_referencia").reset_index(drop=True)

    return df


def calcular_metricas(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula variação diária e médias móveis de 7 e 30 dias."""
    df["variacao_diaria"] = df["valor"].diff()
    df["media_movel_7d"] = df["valor"].rolling(window=7, min_periods=1).mean()
    df["media_movel_30d"] = df["valor"].rolling(window=30, min_periods=1).mean()
    return df


def salvar_tratado(df: pd.DataFrame) -> int:
    """Grava (upsert) o DataFrame tratado na tabela serie_tratada."""
    conn = get_connection()
    cursor = conn.cursor()
    linhas_gravadas = 0

    for _, linha in df.iterrows():
        cursor.execute("""
            INSERT INTO serie_tratada
                (serie_nome, data_referencia, valor, variacao_diaria, media_movel_7d, media_movel_30d, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(serie_nome, data_referencia) DO UPDATE SET
                valor = excluded.valor,
                variacao_diaria = excluded.variacao_diaria,
                media_movel_7d = excluded.media_movel_7d,
                media_movel_30d = excluded.media_movel_30d,
                atualizado_em = datetime('now')
        """, (
            SERIE_NOME,
            linha["data_referencia"].strftime("%Y-%m-%d"),
            float(linha["valor"]),
            None if pd.isna(linha["variacao_diaria"]) else float(linha["variacao_diaria"]),
            None if pd.isna(linha["media_movel_7d"]) else float(linha["media_movel_7d"]),
            None if pd.isna(linha["media_movel_30d"]) else float(linha["media_movel_30d"]),
        ))
        linhas_gravadas += 1

    conn.commit()
    conn.close()
    return linhas_gravadas


def registrar_execucao(status: str, registros: int, mensagem: str = ""):
    """Grava um log da execução do pipeline na tabela de controle."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO pipeline_execucoes (status, registros_processados, mensagem)
        VALUES (?, ?, ?)
    """, (status, registros, mensagem))
    conn.commit()
    conn.close()


def executar_transformacao() -> int:
    """Função principal da etapa de transformação + carga."""
    print(f"[transform_load] Lendo dados RAW da série '{SERIE_NOME}'...")
    df = carregar_raw_como_dataframe()

    if df.empty:
        print("[transform_load] Nenhum dado encontrado na camada RAW. Rode extract.py primeiro.")
        registrar_execucao("vazio", 0, "Nenhum dado RAW disponível")
        return 0

    df = calcular_metricas(df)
    total = salvar_tratado(df)

    print(f"[transform_load] {total} registros gravados na camada TRATADA.")
    registrar_execucao("sucesso", total)
    return total


if __name__ == "__main__":
    # Rodar este arquivo diretamente executa só a transformação:
    # python transform_load.py
    criar_tabelas()
    executar_transformacao()
