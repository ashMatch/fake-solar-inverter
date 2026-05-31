import json

import pandas as pd


def compute_telemetry(df: pd.DataFrame) -> dict:
    total_teorica  = df["geracao_teorica_wh"].sum()
    total_inversor = df["geracao_inversor_wh"].sum()
    total_consumo  = df["consumo_casa_wh"].sum()

    eficiencia_geral = (
        round(float(total_inversor / total_teorica * 100), 2)
        if total_teorica > 0 else None
    )

    # Restrict anomaly detection to daytime rows (teorica > 0 avoids night division by zero)
    dia = df[df["geracao_teorica_wh"] > 0].copy()
    dia["pct_queda"] = (
        (dia["geracao_teorica_wh"] - dia["geracao_inversor_wh"])
        / dia["geracao_teorica_wh"]
        * 100
    )
    falhas = dia[dia["pct_queda"] > 20]

    alertas = [
        f"Falha detectada em {row['timestamp']} — "
        f"Geração do inversor ({row['geracao_inversor_wh']:.1f} Wh) foi "
        f"{row['pct_queda']:.1f}% abaixo da geração teórica ({row['geracao_teorica_wh']:.1f} Wh)."
        for _, row in falhas.iterrows()
    ]

    # json.loads(to_json) converts pandas/numpy scalars to native Python types
    historico = json.loads(df.round(2).to_json(orient="records"))

    return {
        "metricas": {
            "eficiencia_geral_pct":    eficiencia_geral,
            "energia_perdida_wh":      round(float(total_teorica - total_inversor), 2),
            "balanco_energetico_wh":   round(float(total_inversor - total_consumo), 2),
        },
        "alertas":   alertas,
        "historico": historico,
    }
