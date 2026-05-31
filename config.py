from pathlib import Path

PANEL_EFFICIENCY: dict[str, float] = {
    "monocristalino": 0.20,
    "policristalino":  0.16,
    "filme_fino":      0.10,
}

PERFORMANCE_RATIO = 0.80
CSV_PATH = Path("dados_geracao.csv")
