import hashlib
import random
from datetime import datetime

import pandas as pd
from flask import Blueprint, jsonify, request

from analytics import compute_telemetry
from config import CSV_PATH, PANEL_EFFICIENCY, PERFORMANCE_RATIO
from weather import fetch_radiation

inverter_bp = Blueprint("inverter", __name__, url_prefix="/api/inverter")


def _consumo_mock(timestamp: str) -> float:
    """Deterministic household consumption (Wh) keyed by timestamp."""
    hour = int(timestamp[11:13])
    seed = int(hashlib.md5(timestamp.encode()).hexdigest(), 16) % 100_000
    rng  = random.Random(seed)
    if hour < 6:
        return round(rng.uniform(150, 250), 2)
    if hour < 9:
        return round(rng.uniform(400, 600), 2)
    if hour < 18:
        return round(rng.uniform(250, 400), 2)
    if hour < 22:
        return round(rng.uniform(450, 600), 2)
    return round(rng.uniform(200, 350), 2)


@inverter_bp.route("/setup", methods=["POST"])
def setup():
    """
    Busca dados de radiação solar histórica, calcula a geração teórica e
    persiste tudo em dados_geracao.csv como estado 100% saudável.
    """
    body = request.get_json(silent=True)
    if not body:
        return jsonify({"erro": "JSON inválido ou ausente."}), 400

    required = ["latitude", "longitude", "area_painel_m2", "tipo_painel", "data_inicio", "data_fim"]
    missing  = [f for f in required if f not in body]
    if missing:
        return jsonify({"erro": f"Campos obrigatórios ausentes: {missing}"}), 400

    tipo = body["tipo_painel"]
    if tipo not in PANEL_EFFICIENCY:
        return jsonify({
            "erro": f"tipo_painel inválido: '{tipo}'. Opções válidas: {list(PANEL_EFFICIENCY.keys())}"
        }), 400

    try:
        lat         = float(body["latitude"])
        lon         = float(body["longitude"])
        area        = float(body["area_painel_m2"])
        data_inicio = body["data_inicio"]
        data_fim    = body["data_fim"]
        datetime.strptime(data_inicio, "%Y-%m-%d")
        datetime.strptime(data_fim,    "%Y-%m-%d")
    except (ValueError, TypeError) as exc:
        return jsonify({"erro": f"Valor inválido: {exc}"}), 400

    if data_inicio > data_fim:
        return jsonify({"erro": "data_inicio deve ser anterior a data_fim."}), 400

    eficiencia    = PANEL_EFFICIENCY[tipo]
    radiacao_map  = fetch_radiation(lat, lon, data_inicio, data_fim)

    if not radiacao_map:
        return jsonify({
            "erro": (
                "Nenhum dado de radiação solar retornado. "
                "Verifique as coordenadas e o intervalo de datas "
                "(somente datas históricas são suportadas)."
            )
        }), 502

    rows = []
    for ts, radiacao in sorted(radiacao_map.items()):
        teorica = round(radiacao * area * eficiencia * PERFORMANCE_RATIO, 2)
        rows.append({
            "timestamp":           ts,
            "radiacao_wm2":        round(radiacao, 2),
            "geracao_teorica_wh":  teorica,
            "geracao_inversor_wh": teorica,       # 100% saudável no início
            "consumo_casa_wh":     _consumo_mock(ts),
        })

    pd.DataFrame(rows).to_csv(CSV_PATH, index=False)

    return jsonify({
        "mensagem":       "Setup concluído. Edite geracao_inversor_wh no CSV para simular falhas.",
        "arquivo":        str(CSV_PATH),
        "total_registros": len(rows),
        "periodo":        {"inicio": data_inicio, "fim": data_fim},
        "parametros": {
            "tipo_painel":       tipo,
            "eficiencia":        eficiencia,
            "area_painel_m2":    area,
            "performance_ratio": PERFORMANCE_RATIO,
        },
    }), 201


@inverter_bp.route("/telemetry", methods=["GET"])
def telemetry():
    """
    Lê dados_geracao.csv do disco a cada chamada (reflete edições manuais)
    e retorna métricas consolidadas + lista de alertas de falha.
    """
    if not CSV_PATH.exists():
        return jsonify({
            "erro": "Arquivo não encontrado. Execute POST /api/inverter/setup primeiro."
        }), 404

    try:
        df = pd.read_csv(CSV_PATH)
    except Exception as exc:
        return jsonify({"erro": f"Falha ao ler o CSV: {exc}"}), 500

    return jsonify(compute_telemetry(df)), 200
