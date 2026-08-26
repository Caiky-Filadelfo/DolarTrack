"""
scheduler.py
-------------
Automatiza a execução diária do pipeline (extração + transformação),
sem precisar chamar a API manualmente.

Rodar com:
    python scheduler.py

Isso deixa um processo rodando e executando o pipeline todo dia no
horário configurado. Ideal pra deixar rodando em background ou testar
a automação antes de usar uma ferramenta mais robusta (ex: Airflow, cron).
"""

import time
import schedule

from database import criar_tabelas
from extract import executar_extracao
from transform_load import executar_transformacao

HORARIO_EXECUCAO = "08:00"  # ajuste para o horário que preferir (formato 24h)


def rodar_pipeline_completo():
    print("\n[scheduler] Iniciando execução agendada do pipeline...")
    try:
        executar_extracao(dias=7)  # só os últimos dias, já que roda diariamente
        executar_transformacao()
        print("[scheduler] Execução concluída com sucesso.")
    except Exception as erro:
        print(f"[scheduler] ERRO na execução: {erro}")


if __name__ == "__main__":
    criar_tabelas()

    # Roda uma vez imediatamente ao iniciar, e depois agenda a rotina diária
    rodar_pipeline_completo()
    schedule.every().day.at(HORARIO_EXECUCAO).do(rodar_pipeline_completo)

    print(f"[scheduler] Agendado para rodar todo dia às {HORARIO_EXECUCAO}. Pressione Ctrl+C para parar.")
    while True:
        schedule.run_pending()
        time.sleep(60)
