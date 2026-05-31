# Inversor Mock API

Servidor Flask que emula um inversor solar físico para **teste de estresse e detecção de anomalias**.  
Usa um arquivo CSV local como única fonte da verdade — edite os dados manualmente no VS Code e o servidor reflete as mudanças imediatamente, sem chamar APIs externas novamente.

Roda na porta **5002**.

---

## Instalação e execução

```bash
pip install -r requirements.txt
python main.py
```

---

## Estrutura dos arquivos

```
api_inversor/
  ├── main.py        — entry point (create_app + run)
  ├── config.py      — constantes: eficiências, performance ratio, caminho do CSV
  ├── weather.py     — fetch híbrido NASA POWER → Open-Meteo (fallback)
  ├── analytics.py   — cálculo de métricas e alertas de falha
  └── routes.py      — Blueprint com as 2 rotas principais
```

---

## Rotas

### `POST /api/inverter/setup`

Inicializa os dados históricos buscando radiação solar em APIs externas e grava `dados_geracao.csv` com o inversor em estado **100% saudável**.

**Payload:**

```json
{
  "latitude":      -23.55,
  "longitude":     -46.63,
  "area_painel_m2": 10.0,
  "tipo_painel":   "monocristalino",
  "data_inicio":   "2024-01-01",
  "data_fim":      "2024-01-31"
}
```

| Campo | Tipo | Descrição |
|---|---|---|
| `latitude` / `longitude` | float | Coordenadas do local de instalação |
| `area_painel_m2` | float | Área total dos painéis em m² |
| `tipo_painel` | string | `monocristalino` (20%), `policristalino` (16%), `filme_fino` (10%) |
| `data_inicio` / `data_fim` | `YYYY-MM-DD` | Intervalo histórico (somente datas passadas) |

**Fórmula de geração teórica:**

```
Geracao_Teorica_Wh = Radiacao_Wm2 × Area_Painel_m2 × Eficiencia × 0.80
```

O `0.80` é o Performance Ratio — fator fixo que desconta perdas reais (cabeamento, temperatura, sujeira).

**Exemplo de resposta — 201 Created:**

```json
{
  "mensagem": "Setup concluído. Edite geracao_inversor_wh no CSV para simular falhas.",
  "arquivo": "dados_geracao.csv",
  "total_registros": 744,
  "periodo": { "inicio": "2024-01-01", "fim": "2024-01-31" },
  "parametros": {
    "tipo_painel": "monocristalino",
    "eficiencia": 0.20,
    "area_painel_m2": 10.0,
    "performance_ratio": 0.80
  }
}
```

---

### `GET /api/inverter/telemetry`

Lê `dados_geracao.csv` **do disco a cada requisição** e retorna métricas consolidadas + alertas de falha.  
Não chama APIs externas. Edições manuais no CSV são refletidas instantaneamente.

**Exemplo de resposta — 200 OK:**

```json
{
  "metricas": {
    "eficiencia_geral_pct": 87.4,
    "energia_perdida_wh": 1520.3,
    "balanco_energetico_wh": -320.0
  },
  "alertas": [
    "Falha detectada em 2024-01-15T10:00 — Geração do inversor (30.0 Wh) foi 75.0% abaixo da geração teórica (120.0 Wh)."
  ],
  "historico": [
    {
      "timestamp": "2024-01-01T00:00",
      "radiacao_wm2": 0.0,
      "geracao_teorica_wh": 0.0,
      "geracao_inversor_wh": 0.0,
      "consumo_casa_wh": 198.4
    }
  ]
}
```

| Campo de `metricas` | Descrição |
|---|---|
| `eficiencia_geral_pct` | `(Σ inversor / Σ teórico) × 100` |
| `energia_perdida_wh` | `Σ teórico − Σ inversor` |
| `balanco_energetico_wh` | `Σ inversor − Σ consumo` (positivo = crédito gerado, negativo = puxou da rede) |

Alertas são emitidos para **toda hora onde a queda ultrapassar 20%** em relação à geração teórica.

---

## Estrutura do CSV

```
timestamp,radiacao_wm2,geracao_teorica_wh,geracao_inversor_wh,consumo_casa_wh
2024-01-01T06:00,45.2,72.32,72.32,312.5
2024-01-01T07:00,210.8,337.28,337.28,428.1
```

> **`geracao_inversor_wh` é a coluna que você edita** para simular falhas.  
> `geracao_teorica_wh` permanece como referência do comportamento ideal.

---

## Fluxo de uso

```
1. POST /api/inverter/setup   →  gera dados_geracao.csv
2. Abra dados_geracao.csv no VS Code
3. Reduza alguns valores de geracao_inversor_wh (ex: 30% do teórico)
4. GET /api/inverter/telemetry  →  alertas aparecem nas horas editadas
```

---

## Fonte dos dados de radiação

| Fonte | URL base | Prioridade |
|---|---|---|
| NASA POWER | `power.larc.nasa.gov/api/temporal/hourly/point` | 1ª tentativa |
| Open-Meteo Archive | `archive-api.open-meteo.com/v1/archive` | Fallback automático |

Parâmetro usado: `ALLSKY_SFC_SW_DWN` (NASA) / `shortwave_radiation` (Open-Meteo) — radiação solar de superfície em W/m².

---

## Status HTTP

| Código | Situação |
|---|---|
| `201` | Setup concluído, CSV gerado |
| `400` | JSON inválido, campo faltando ou valor inaceitável |
| `404` | CSV não encontrado (setup ainda não foi executado) |
| `502` | Nenhuma API de clima retornou dados válidos |
