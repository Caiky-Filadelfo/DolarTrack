"""
app.py
-------
Servidor da API (Flask). É nele que o seu frontend (HTML/CSS/JS) vai bater
para buscar os dados tratados e para disparar a atualização do pipeline.

Rodar com:
    python app.py

Endpoints disponíveis:
    GET  /api/saude                  -> verifica se o servidor está no ar
    GET  /api/serie?dias=30          -> lista os últimos N dias tratados
    GET  /api/serie/atual            -> valor mais recente
    GET  /api/serie/estatisticas     -> mínimo, máximo, média do período
    POST /api/pipeline/executar      -> roda extração + transformação na hora
"""

import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

from database import get_connection, criar_tabelas
from extract import executar_extracao
from transform_load import executar_transformacao

load_dotenv()

SERIE_NOME = os.getenv("SERIE_NOME", "dolar")
FLASK_PORT = int(os.getenv("FLASK_PORT", 5000))

app = Flask(__name__)
CORS(app)  # permite que seu HTML/JS (rodando em outra origem/porta) acesse a API


@app.route("/api/saude", methods=["GET"])
def saude():
    """Endpoint simples pra checar se o servidor está de pé."""
    return jsonify({"status": "ok", "serie": SERIE_NOME})

@app.route("/api/usuario", methods=["POST"])
def criar_usuario():
    """Salva o nome informado no login."""
    dados = request.get_json()

    if not dados or not dados.get("nome"):
        return jsonify({"erro": "Nome é obrigatório."}), 400

    nome = dados["nome"].strip()

    if not nome:
        return jsonify({"erro": "Nome é obrigatório."}), 400

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO usuarios (nome) VALUES (?)",
        (nome,)
    )

    usuario_id = cursor.lastrowid

    conn.commit()
    conn.close()

    return jsonify({
        "id": usuario_id,
        "nome": nome
    }), 201


@app.route("/api/usuario/atual", methods=["GET"])
def usuario_atual():
    """Retorna o último usuário que entrou no sistema."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, nome, criado_em
        FROM usuarios
        ORDER BY id DESC
        LIMIT 1
    """)

    usuario = cursor.fetchone()
    conn.close()

    if usuario is None:
        return jsonify({}), 200

    return jsonify(dict(usuario))


@app.route("/api/serie", methods=["GET"])
def listar_serie():
    """Retorna os últimos N dias da série tratada. Padrão: 30 dias."""
    dias = request.args.get("dias", default=30, type=int)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT data_referencia, valor, variacao_diaria, media_movel_7d, media_movel_30d
        FROM serie_tratada
        WHERE serie_nome = ?
        ORDER BY data_referencia DESC
        LIMIT ?
    """, (SERIE_NOME, dias))
    linhas = cursor.fetchall()
    conn.close()

    resultado = [dict(linha) for linha in linhas]
    resultado.reverse()  # devolve em ordem cronológica (mais antigo -> mais recente)

    return jsonify(resultado)


@app.route("/api/serie/atual", methods=["GET"])
def valor_atual():
    """Retorna o valor mais recente disponível."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT data_referencia, valor, variacao_diaria, media_movel_7d, media_movel_30d
        FROM serie_tratada
        WHERE serie_nome = ?
        ORDER BY data_referencia DESC
        LIMIT 1
    """, (SERIE_NOME,))
    linha = cursor.fetchone()
    conn.close()

    if linha is None:
        return jsonify({"erro": "Nenhum dado disponível. Rode o pipeline primeiro."}), 404

    return jsonify(dict(linha))


@app.route("/api/serie/estatisticas", methods=["GET"])
def estatisticas():
    """Retorna mínimo, máximo e média do período disponível."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MIN(valor) AS minimo, MAX(valor) AS maximo, AVG(valor) AS media, COUNT(*) AS total_dias
        FROM serie_tratada
        WHERE serie_nome = ?
    """, (SERIE_NOME,))
    linha = cursor.fetchone()
    conn.close()

    return jsonify(dict(linha))


@app.route("/api/pipeline/executar", methods=["POST"])
def executar_pipeline():
    """Dispara a extração + transformação na hora (chamado pelo frontend ou por um botão)."""
    try:
        novos_raw = executar_extracao(dias=90)
        total_tratado = executar_transformacao()
        return jsonify({
            "status": "sucesso",
            "novos_registros_raw": novos_raw,
            "registros_tratados": total_tratado,
        })
    except Exception as erro:
        return jsonify({"status": "erro", "mensagem": str(erro)}), 500


if __name__ == "__main__":
    criar_tabelas()
    print(f"[app] Servidor rodando em http://localhost:{FLASK_PORT}")
    app.run(debug=True, port=FLASK_PORT)
