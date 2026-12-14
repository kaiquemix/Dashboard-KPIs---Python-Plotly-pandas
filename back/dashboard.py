r"""
Dashboard de KPIs simulado (Python + pandas + plotly)

Gera uma base de vendas fictícia, calcula os KPIs e monta um
dashboard HTML interativo e autocontido (abre direto no navegador).

Uso:  .\.venv\Scripts\python.exe dashboard.py
"""

from pathlib import Path
from datetime import datetime
import base64
import json
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

# O script vive em dashboard-antigo/back/; a raiz do projeto fica dois níveis acima.
RAIZ_ANTIGO = Path(__file__).resolve().parent.parent
BASE = RAIZ_ANTIGO.parent
PASTA_DADOS = RAIZ_ANTIGO / "dados"
PASTA_FONTES = RAIZ_ANTIGO / "fonts"
PASTA_APP_DADOS = BASE / "dashboard-react" / "src" / "dados"
PASTA_DADOS.mkdir(exist_ok=True)


def css_fontes() -> str:
    """Embede o Geist (fonte do shadcn/ui) para o HTML funcionar offline."""
    blocos = []
    for peso, arquivo in ((400, "geist-400.ttf"),
                          (500, "geist-500.ttf"),
                          (600, "geist-600.ttf")):
        caminho = PASTA_FONTES / arquivo
        if not caminho.exists():
            continue
        b64 = base64.b64encode(caminho.read_bytes()).decode("ascii")
        blocos.append(
            f"@font-face{{font-family:'Geist';font-style:normal;font-weight:{peso};"
            f"font-display:swap;src:url(data:font/ttf;base64,{b64}) format('truetype');}}"
        )
    return "".join(blocos)

# Paletas inspiradas no shadcn/ui (zinc + chart colors)
CORES_CLARO = {
    "primaria": "#2563eb",   # chart blue
    "texto": "#09090b",      # zinc-950
    "suave": "#71717a",      # zinc-500
    "grade": "#e4e4e7",      # zinc-200
    "cartao": "#ffffff",
    "tooltip": "#ffffff",
}
CORES_ESCURO = {
    "primaria": "#60a5fa",   # blue-400: lê melhor no fundo escuro
    "texto": "#fafafa",      # zinc-50
    "suave": "#a1a1aa",      # zinc-400
    "grade": "#3f3f46",      # zinc-700
    "cartao": "#18181b",     # zinc-900
    "tooltip": "#18181b",
}
PALETA_CLARA = ["#2563eb", "#16a34a", "#d97706", "#dc2626", "#7c3aed"]
PALETA_ESCURA = ["#60a5fa", "#4ade80", "#fbbf24", "#fb7185", "#a78bfa"]

# Variáveis usadas pelas funções de gráfico; trocadas antes de cada renderização
CORES = CORES_CLARO
PALETA = PALETA_CLARA


def aplicar_tema(nome: str) -> None:
    """Seleciona a paleta usada na construção dos gráficos."""
    global CORES, PALETA
    escuro = nome == "escuro"
    CORES = CORES_ESCURO if escuro else CORES_CLARO
    PALETA = PALETA_ESCURA if escuro else PALETA_CLARA


# ---------------------------------------------------------------------------
# 1) SIMULAÇÃO DOS DADOS
# ---------------------------------------------------------------------------
def gerar_dados(seed: int = 42, meses: int = 24) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    fim = pd.Timestamp.today().normalize()
    inicio = (fim - pd.DateOffset(months=meses)).normalize() + pd.Timedelta(days=1)
    datas = pd.date_range(inicio, fim, freq="D")

    produtos = [
        ("Notebook Pro 14", 4299.0, 0.28, 0.18),
        ("Smartphone X", 2499.0, 0.22, 0.20),
        ("Fone Bluetooth", 349.0, 0.45, 0.16),
        ("Monitor 27\"", 1299.0, 0.30, 0.12),
        ("Teclado Mecânico", 459.0, 0.40, 0.10),
        ("Mouse Gamer", 219.0, 0.42, 0.10),
        ("Webcam HD", 289.0, 0.35, 0.07),
        ("Hub USB-C", 159.0, 0.38, 0.07),
    ]
    nomes = [p[0] for p in produtos]
    precos = np.array([p[1] for p in produtos])
    margens = np.array([p[2] for p in produtos])
    pesos = np.array([p[3] for p in produtos])

    canais = ["Online", "Marketplace", "Loja Física", "Televendas"]
    pesos_canal = np.array([0.52, 0.24, 0.18, 0.06])

    regioes = ["Sudeste", "Sul", "Nordeste", "Centro-Oeste", "Norte"]
    pesos_regiao = np.array([0.45, 0.22, 0.16, 0.11, 0.06])

    # Fatores de sazonalidade
    fator_mes = {1: 1.05, 2: 0.90, 3: 0.98, 4: 0.97, 5: 1.00, 6: 1.02,
                 7: 0.95, 8: 1.00, 9: 1.03, 10: 1.05, 11: 1.25, 12: 1.40}
    fator_dia = {0: 1.00, 1: 0.98, 2: 1.02, 3: 1.05,
                 4: 1.15, 5: 1.25, 6: 1.10}

    meses_decorridos = np.array([(d.year - datas[0].year) * 12 + d.month
                                 for d in datas]) - datas[0].month
    tendencia = (1.012) ** meses_decorridos

    lam = np.array([38 * tendencia[i]
                    * fator_mes[d.month] * fator_dia[d.day_of_week]
                    for i, d in enumerate(datas)])

    qtd_pedidos = rng.poisson(lam)
    datas_pedido = np.repeat(datas, qtd_pedidos)
    n = len(datas_pedido)

    # Descontos por canal (marketplace desconta mais)
    desc_opcoes = np.array([0.0, 0.05, 0.10, 0.15])
    desc_pesos = np.array([0.40, 0.30, 0.20, 0.10])

    idx_prod = rng.choice(len(nomes), size=n, p=pesos)
    canal = rng.choice(canais, size=n, p=pesos_canal)
    regiao = rng.choice(regioes, size=n, p=pesos_regiao)

    qtd = rng.choice([1, 1, 1, 2, 2, 3], size=n)
    preco_unit = precos[idx_prod] * (1 + rng.normal(0, 0.02, n)).round(2)

    desconto = rng.choice(desc_opcoes, size=n, p=desc_pesos)
    desconto = np.where(canal == "Marketplace",
                        np.clip(desconto + 0.05, 0, 0.25), desconto)

    receita = qtd * preco_unit * (1 - desconto)
    custo = qtd * preco_unit * (1 - margens[idx_prod]) * (1 - desconto)

    df = pd.DataFrame({
        "data": datas_pedido,
        "produto": np.array(nomes)[idx_prod],
        "canal": canal,
        "regiao": regiao,
        "quantidade": qtd,
        "preco_unitario": preco_unit.round(2),
        "desconto": desconto.round(2),
        "receita": receita.round(2),
        "custo": custo.round(2),
    })
    df["margem"] = df["receita"] - df["custo"]
    return df.sort_values("data").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2) CÁLCULO DOS KPIs
# ---------------------------------------------------------------------------
def formatar_brl(v: float) -> str:
    s = f"{v:,.0f}".replace(",", ".")
    if abs(v) >= 1_000_000:
        return f"R$ {v/1_000_000:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " mi"
    return f"R$ {s}"


def formatar_num(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def calcular_kpis(df: pd.DataFrame):
    ultimo_dia = df["data"].max()
    corte_12m = ultimo_dia - pd.Timedelta(days=365)
    corte_24m = ultimo_dia - pd.Timedelta(days=730)
    corte_30d = ultimo_dia - pd.Timedelta(days=30)
    corte_60d = ultimo_dia - pd.Timedelta(days=60)

    def bloco(inicio, fim):
        d = df[(df["data"] > inicio) & (df["data"] <= fim)]
        receita = d["receita"].sum()
        pedidos = len(d)
        margem = d["margem"].sum() / receita if receita else 0
        return {
            "receita": receita,
            "pedidos": pedidos,
            "ticket": receita / pedidos if pedidos else 0,
            "margem": margem,
        }

    atual = bloco(corte_12m, ultimo_dia)
    anterior = bloco(corte_24m, corte_12m)
    ult30 = bloco(corte_30d, ultimo_dia)
    ant30 = bloco(corte_60d, corte_30d)

    # Receita mensal + meta
    mensal = (df.set_index("data")["receita"].resample("MS").sum()
              .reset_index().rename(columns={"data": "mes"}))
    mensal = mensal[mensal["mes"] < ultimo_dia.replace(day=1)]  # meses fechados
    base = mensal["receita"].mean()
    mensal["meta"] = [base * (1 + 0.012 * i) * 1.02 for i in range(len(mensal))]

    ultimo_mes = mensal.iloc[-1]
    atingimento = ultimo_mes["receita"] / ultimo_mes["meta"]

    kpis = {
        "periodo": (df["data"].min(), ultimo_dia),
        "receita": atual["receita"],
        "receita_delta": (atual["receita"] / anterior["receita"] - 1) if anterior["receita"] else 0,
        "pedidos": atual["pedidos"],
        "pedidos_delta": (atual["pedidos"] / anterior["pedidos"] - 1) if anterior["pedidos"] else 0,
        "ticket": atual["ticket"],
        "ticket_delta": (atual["ticket"] / anterior["ticket"] - 1) if anterior["ticket"] else 0,
        "margem": atual["margem"],
        "margem_delta": atual["margem"] - anterior["margem"],
        "ult30": ult30["receita"],
        "ult30_delta": (ult30["receita"] / ant30["receita"] - 1) if ant30["receita"] else 0,
        "mes_ref": ultimo_mes["mes"],
        "mes_receita": ultimo_mes["receita"],
        "mes_meta": ultimo_mes["meta"],
        "atingimento": atingimento,
        "mensal": mensal,
    }
    return kpis


# ---------------------------------------------------------------------------
# 3) GRÁFICOS
# ---------------------------------------------------------------------------
def estilo(fig, titulo, altura=320):
    # O título fica no CardHeader (componente shadcn), não dentro do Plotly.
    fig.update_layout(
        template="plotly_white",
        height=altura,
        margin=dict(l=4, r=12, t=8, b=4),
        font=dict(family="Geist, Inter, system-ui, sans-serif",
                  size=11, color=CORES["suave"]),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        hoverlabel=dict(
            bgcolor=CORES["tooltip"],
            bordercolor=CORES["grade"],
            font=dict(family="Geist, Inter, system-ui, sans-serif",
                      size=11, color=CORES["texto"]),
        ),
    )
    fig.update_xaxes(showgrid=False, linecolor=CORES["grade"], linewidth=1,
                     ticks="outside", tickcolor="rgba(0,0,0,0)",
                     tickfont=dict(size=11, color=CORES["suave"]))
    fig.update_yaxes(gridcolor="#f4f4f5", zeroline=False,
                     tickfont=dict(size=11, color=CORES["suave"]))
    return fig


def grafico_receita_meta(kpis):
    m = kpis["mensal"]
    fig = go.Figure()
    fig.add_bar(x=m["mes"], y=m["receita"], name="Receita",
                marker_color=CORES["primaria"], marker_line_width=0,
                opacity=0.9,
                hovertemplate="%{x|%b/%y}<br>Receita: R$ %{y:,.0f}<extra></extra>")
    fig.add_scatter(x=m["mes"], y=m["meta"], name="Meta", mode="lines",
                    line=dict(color=CORES["suave"], width=2, dash="dot"),
                    hovertemplate="Meta: R$ %{y:,.0f}<extra></extra>")
    estilo(fig, "Receita mensal vs. meta", 340)
    fig.update_layout(showlegend=True,
                      legend=dict(orientation="h", y=1.15, x=1, xanchor="right",
                                  bgcolor="rgba(0,0,0,0)", font=dict(size=11, color=CORES["suave"])))
    fig.update_yaxes(tickprefix="R$ ", tickformat=",.0f")
    fig.update_xaxes(tickformat="%b/%y", nticks=8)
    return fig


def grafico_canal(df):
    d = (df[df["data"] > df["data"].max() - pd.Timedelta(days=365)]
         .groupby("canal")["receita"].sum().sort_values(ascending=False))
    fig = go.Figure(go.Pie(labels=d.index, values=d.values, hole=0.62,
                           marker=dict(colors=PALETA[:len(d)],
                                       line=dict(color=CORES["cartao"], width=2)),
                           textinfo="label+percent",
                           textposition="outside",
                           hovertemplate="%{label}<br>R$ %{value:,.0f} (%{percent})<extra></extra>"))
    fig.update_traces(textfont=dict(size=11, color=CORES["texto"]))
    estilo(fig, "Receita por canal (12 meses)", 340)
    fig.update_layout(showlegend=False, margin=dict(l=30, r=30, t=46, b=10))
    return fig


def grafico_produtos(df):
    d = (df[df["data"] > df["data"].max() - pd.Timedelta(days=365)]
         .groupby("produto")["receita"].sum().sort_values().tail(8))
    fig = go.Figure(go.Bar(x=d.values, y=d.index, orientation="h",
                           marker_color=CORES["primaria"], marker_line_width=0,
                           opacity=0.9,
                           hovertemplate="%{y}<br>R$ %{x:,.0f}<extra></extra>"))
    estilo(fig, "Top produtos por receita (12 meses)", 340)
    fig.update_xaxes(tickprefix="R$ ", tickformat=",.0f", showgrid=True,
                     gridcolor="#f4f4f5")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11, color=CORES["texto"]))
    return fig


def grafico_regioes(df):
    d = (df[df["data"] > df["data"].max() - pd.Timedelta(days=365)]
         .groupby("regiao")["receita"].sum().sort_values(ascending=False))
    fig = go.Figure(go.Bar(x=d.index, y=d.values, marker_color=CORES["primaria"],
                           marker_line_width=0, opacity=0.85,
                           hovertemplate="%{x}<br>R$ %{y:,.0f}<extra></extra>"))
    estilo(fig, "Receita por região (12 meses)", 340)
    fig.update_yaxes(tickprefix="R$ ", tickformat=",.0f")
    fig.update_xaxes(tickfont=dict(size=11, color=CORES["texto"]))
    return fig


def grafico_diario(df):
    d = df.groupby("data")["receita"].sum()
    d = d[d.index > d.index.max() - pd.Timedelta(days=120)]
    mm = d.rolling(7).mean()
    fig = go.Figure()
    fig.add_scatter(x=d.index, y=d.values, mode="lines", name="Diária",
                    line=dict(color="rgba(37,99,235,0.20)", width=1),
                    hovertemplate="%{x|%d/%m}<br>R$ %{y:,.0f}<extra></extra>")
    fig.add_scatter(x=mm.index, y=mm.values, mode="lines", name="Média móvel 7d",
                    line=dict(color=CORES["primaria"], width=2),
                    hovertemplate="MM7: R$ %{y:,.0f}<extra></extra>")
    estilo(fig, "Receita diária — últimos 120 dias", 320)
    fig.update_layout(showlegend=True,
                      legend=dict(orientation="h", y=1.15, x=1, xanchor="right",
                                  bgcolor="rgba(0,0,0,0)", font=dict(size=11, color=CORES["suave"])))
    fig.update_yaxes(tickprefix="R$ ", tickformat=",.0f")
    return fig


def figura_margem(df):
    d = df.set_index("data")
    m = pd.DataFrame({
        "receita": d["receita"].resample("MS").sum(),
        "margem": d["margem"].resample("MS").sum(),
    })
    m = m[m.index < df["data"].max().replace(day=1)]
    m["pct"] = m["margem"] / m["receita"] * 100
    fig = go.Figure(go.Scatter(x=m.index, y=m["pct"], mode="lines+markers",
                               line=dict(color=CORES["primaria"], width=2),
                               marker=dict(size=5, color=CORES["primaria"]),
                               fill="tozeroy", fillcolor="rgba(37,99,235,0.06)",
                               hovertemplate="%{x|%b/%y}<br>Margem: %{y:.1f}%<extra></extra>"))
    estilo(fig, "Margem bruta % mensal", 320)
    fig.update_yaxes(ticksuffix="%", range=[max(0, m["pct"].min() - 2), m["pct"].max() + 2])
    fig.update_xaxes(tickformat="%b/%y", nticks=8)
    return fig


# ---------------------------------------------------------------------------
# 4) HTML
# ---------------------------------------------------------------------------
CSS = """
/* Design tokens do shadcn/ui */
:root{
  --background:#fafafa; --foreground:#09090b;
  --card:#ffffff; --card-foreground:#09090b;
  --popover:#ffffff; --popover-foreground:#09090b;
  --primary:#18181b; --primary-foreground:#fafafa;
  --secondary:#f4f4f5; --secondary-foreground:#18181b;
  --muted:#f4f4f5; --muted-foreground:#71717a;
  --accent:#f4f4f5; --accent-foreground:#18181b;
  --destructive:#dc2626; --success:#16a34a;
  --border:#e4e4e7; --input:#e4e4e7; --ring:#a1a1aa;
  --radius:0.5rem; --shadow:0 1px 2px 0 rgb(0 0 0 / .05);
  color-scheme:light;
}
:root[data-theme="escuro"]{
  --background:#09090b; --foreground:#fafafa;
  --card:#18181b; --card-foreground:#fafafa;
  --popover:#18181b; --popover-foreground:#fafafa;
  --primary:#fafafa; --primary-foreground:#18181b;
  --secondary:#27272a; --secondary-foreground:#fafafa;
  --muted:#27272a; --muted-foreground:#a1a1aa;
  --accent:#27272a; --accent-foreground:#fafafa;
  --destructive:#dc2626; --success:#22c55e;
  --border:#27272a; --input:#3f3f46; --ring:#71717a;
  --shadow:0 1px 2px 0 rgb(0 0 0 / .3);
  color-scheme:dark;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--background);color:var(--foreground);
  font-family:"Geist", Inter, "Segoe UI", system-ui, sans-serif;
  font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased;
  padding:28px 24px 44px;transition:background-color .2s,color .2s}
.wrap{max-width:1240px;margin:0 auto}

/* Cabeçalho */
header{display:flex;justify-content:space-between;align-items:flex-start;
  flex-wrap:wrap;gap:14px;margin-bottom:24px;
  padding-bottom:20px;border-bottom:1px solid var(--border)}
header h1{font-size:20px;font-weight:600;letter-spacing:-.03em;line-height:1.3}
header p{color:var(--muted-foreground);font-size:13px;margin-top:3px}
.acoes{display:flex;align-items:center;gap:10px;flex-wrap:wrap}

/* Badge (variant secondary) */
.badge{display:inline-flex;align-items:center;border-radius:999px;
  border:1px solid transparent;background:var(--secondary);
  color:var(--secondary-foreground);font-size:11px;font-weight:500;
  line-height:1.4;padding:4px 10px;white-space:nowrap}

/* Button (variant outline) */
.tema-btn{display:inline-flex;align-items:center;justify-content:center;
  height:36px;width:36px;padding:0;background:var(--background);
  color:var(--foreground);border:1px solid var(--input);
  border-radius:6px;font-size:14px;font-weight:500;cursor:pointer;
  transition:background-color .15s,color .15s}
.tema-btn:hover{background:var(--accent);color:var(--accent-foreground)}
.tema-btn:focus-visible{outline:none;
  box-shadow:0 0 0 2px var(--background),0 0 0 4px var(--ring)}
.tema-btn svg{width:16px;height:16px;stroke:currentColor;fill:none;
  stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.sol{display:none}
:root[data-theme="escuro"] .lua{display:none}
:root[data-theme="escuro"] .sol{display:block}

/* Card / CardHeader / CardTitle / CardDescription / CardContent / CardFooter */
.card{background:var(--card);color:var(--card-foreground);
  border:1px solid var(--border);border-radius:var(--radius);
  box-shadow:var(--shadow);transition:background-color .2s,border-color .2s}
.card-header{display:flex;flex-direction:column;gap:3px;
  padding:18px 20px 14px;border-bottom:1px solid var(--border)}
.card-title{font-size:14px;font-weight:600;line-height:1.4;letter-spacing:-.01em}
.card-description{font-size:12px;color:var(--muted-foreground)}
.card-content{padding:16px 20px}
.card-footer{display:flex;align-items:center;gap:8px;flex-wrap:wrap;
  padding:12px 20px 16px;border-top:1px solid var(--border)}

/* KPI cards */
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:16px}
.kpi .card-header{padding:14px 18px 10px;border:0}
.kpi .card-title{font-size:11px;font-weight:500;text-transform:uppercase;
  letter-spacing:.08em;color:var(--muted-foreground)}
.kpi .card-content{padding:2px 18px 12px}
.kpi .card-footer{padding:10px 18px 16px;border:0}
.valor{font-size:26px;font-weight:600;letter-spacing:-.04em;
  line-height:1.1;font-variant-numeric:tabular-nums}
.delta{font-size:12px;font-weight:600}
.vs{color:var(--muted-foreground);font-weight:400;font-size:12px}
.pos{color:var(--success)} .neg{color:var(--destructive)}

/* Progress */
.progress{height:6px;width:100%;overflow:hidden;border-radius:999px;
  background:var(--secondary);margin-top:10px}
.progress-indicator{height:100%;background:var(--primary);
  border-radius:999px;transition:width .3s}

/* Gráficos */
.grade{display:grid;grid-template-columns:2fr 1fr;gap:16px;margin-bottom:16px}
.grade.duas{grid-template-columns:1fr 1fr}
.grafico .card-header{padding:16px 18px 12px}
.grafico .card-content{padding:8px 10px 4px}
.plot{width:100%;height:340px}
.plot.pequeno{height:320px}

footer{margin-top:28px;padding-top:18px;border-top:1px solid var(--border);
  text-align:center;color:var(--muted-foreground);font-size:12px}

@media(max-width:900px){
  body{padding:20px 16px 36px}
  .kpis{grid-template-columns:repeat(2,1fr)}
  .grade,.grade.duas{grid-template-columns:1fr}
}
@media(max-width:560px){.kpis{grid-template-columns:1fr}}
"""


def cartao_kpi(rotulo, valor, delta_txt, delta_valor, tipo="pct", progresso=None):
    if tipo == "pct":
        seta = "▲" if delta_valor >= 0 else "▼"
        txt = f"{seta} {abs(delta_valor)*100:.1f}%"
    elif tipo == "pp":
        seta = "▲" if delta_valor >= 0 else "▼"
        txt = f"{seta} {abs(delta_valor)*100:.1f} p.p."
    else:
        seta = "▲" if delta_valor >= 0 else "▼"
        txt = f"{seta} {'acima' if delta_valor >= 0 else 'abaixo'} da meta"
    classe = "pos" if delta_valor >= 0 else "neg"

    barra = ""
    if progresso is not None:
        barra = (f'<div class="progress" role="progressbar" '
                 f'aria-valuenow="{progresso*100:.0f}" aria-valuemin="0" aria-valuemax="100">'
                 f'<div class="progress-indicator" style="width:{min(progresso, 1)*100:.1f}%"></div>'
                 f'</div>')

    return f"""
    <div class="card kpi">
      <div class="card-header"><h3 class="card-title">{rotulo}</h3></div>
      <div class="card-content">
        <div class="valor">{valor}</div>
        {barra}
      </div>
      <div class="card-footer">
        <span class="delta {classe}">{txt}</span>
        <span class="vs">{delta_txt}</span>
      </div>
    </div>"""


METADADOS_GRAFICOS = {
    "g-receita": ("Receita mensal", "Receita realizada versus meta, por mês"),
    "g-canal": ("Receita por canal", "Participação nos últimos 12 meses"),
    "g-produtos": ("Top produtos", "Maiores receitas nos últimos 12 meses"),
    "g-regioes": ("Receita por região", "Distribuição nos últimos 12 meses"),
    "g-diario": ("Receita diária", "Média móvel de 7 dias — últimos 120 dias"),
    "g-margem": ("Margem bruta", "Percentual de margem mês a mês"),
}


def cartao_grafico(id_: str) -> str:
    titulo, descricao = METADADOS_GRAFICOS[id_]
    classe = "plot pequeno" if id_ in ("g-diario", "g-margem") else "plot"
    return f"""
    <div class="card grafico">
      <div class="card-header">
        <h3 class="card-title">{titulo}</h3>
        <p class="card-description">{descricao}</p>
      </div>
      <div class="card-content"><div id="{id_}" class="{classe}"></div></div>
    </div>"""


def montar_html(kpis, figuras) -> str:
    """figuras = {"claro": {id: fig}, "escuro": {id: fig}}."""
    inicio, fim = kpis["periodo"]
    periodo = f"{inicio:%d/%m/%Y} – {fim:%d/%m/%Y}"

    cards = "".join([
        cartao_kpi("Receita (12 meses)", formatar_brl(kpis["receita"]),
                   "vs 12 meses anteriores", kpis["receita_delta"]),
        cartao_kpi("Pedidos (12 meses)", formatar_num(kpis["pedidos"]),
                   "vs 12 meses anteriores", kpis["pedidos_delta"]),
        cartao_kpi("Ticket médio", formatar_brl(kpis["ticket"]),
                   "vs 12 meses anteriores", kpis["ticket_delta"]),
        cartao_kpi("Margem bruta", f"{kpis['margem']*100:.1f}%",
                   "vs 12 meses anteriores", kpis["margem_delta"], tipo="pp"),
        cartao_kpi("Receita (30 dias)", formatar_brl(kpis["ult30"]),
                   "vs 30 dias anteriores", kpis["ult30_delta"]),
        cartao_kpi(f"Meta — {kpis['mes_ref']:%b/%y}", f"{kpis['atingimento']:.0%}",
                   f"meta {formatar_brl(kpis['mes_meta'])}", kpis["atingimento"] - 1,
                   tipo="meta", progresso=kpis["atingimento"]),
    ])

    # Cada tema guarda o JSON de todas as figuras; o JS desenha o tema ativo.
    config = {
        tema: {id_: fig.to_json() for id_, fig in figs.items()}
        for tema, figs in figuras.items()
    }
    config_json = json.dumps(config, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard de KPIs — Vendas</title>
<script>document.documentElement.dataset.theme = localStorage.getItem('dash-tema') || 'escuro';</script>
<style>{css_fontes()}
{CSS}</style>
<script>{get_plotlyjs()}</script>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Dashboard de KPIs</h1>
      <p>Visão geral de vendas · dados simulados · {periodo}</p>
    </div>
    <div class="acoes">
      <div class="badge">Atualizado em {datetime.now():%d/%m/%Y %H:%M}</div>
      <button class="tema-btn" id="tema-btn" type="button" aria-label="Alternar tema claro/escuro">
        <svg class="lua" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        <svg class="sol" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>
      </button>
    </div>
  </header>

  <section class="kpis">{cards}</section>

  <section class="grade">
    {cartao_grafico("g-receita")}
    {cartao_grafico("g-canal")}
  </section>

  <section class="grade duas">
    {cartao_grafico("g-produtos")}
    {cartao_grafico("g-regioes")}
  </section>

  <section class="grade duas">
    {cartao_grafico("g-diario")}
    {cartao_grafico("g-margem")}
  </section>

  <footer>Projeto demonstrativo · dados 100% fictícios gerados com pandas/NumPy</footer>
</div>

<script id="config-graficos" type="application/json">{config_json}</script>
<script>
(function(){{
  var config = JSON.parse(document.getElementById('config-graficos').textContent);
  var btn = document.getElementById('tema-btn');
  var tema = document.documentElement.dataset.theme;

  function desenhar(){{
    Object.keys(config[tema]).forEach(function(id){{
      Plotly.newPlot(id, JSON.parse(config[tema][id]),
                     {{responsive: true}},
                     {{displayModeBar: false, responsive: true}});
    }});
    btn.title = tema === 'escuro' ? 'Mudar para tema claro' : 'Mudar para tema escuro';
  }}

  btn.addEventListener('click', function(){{
    tema = tema === 'escuro' ? 'claro' : 'escuro';
    document.documentElement.dataset.theme = tema;
    localStorage.setItem('dash-tema', tema);
    desenhar();
  }});

  desenhar();
}})();
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# 5) EXPORTAÇÃO PARA O APP REACT
# ---------------------------------------------------------------------------
def exportar_json_react(df: pd.DataFrame, kpis) -> Path:
    """Exporta os agregados prontos para o dashboard React/Recharts."""
    PASTA_APP_DADOS.mkdir(parents=True, exist_ok=True)
    ultimos_12m = df["data"].max() - pd.Timedelta(days=365)

    mensal = kpis["mensal"].copy()
    margens = df.set_index("data")
    margem_mensal = (margens["margem"].resample("MS").sum()
                     / margens["receita"].resample("MS").sum())
    mensal["margem"] = [round(float(margem_mensal.get(m, 0)) * 100, 2)
                        for m in mensal["mes"]]

    def soma_por(coluna):
        d = (df[df["data"] > ultimos_12m].groupby(coluna)["receita"]
             .sum().sort_values(ascending=False))
        return [{"name": str(k), "value": round(float(v), 2)} for k, v in d.items()]

    diario = df.groupby("data")["receita"].sum()
    diario = diario[diario.index > diario.index.max() - pd.Timedelta(days=120)]
    media_movel = diario.rolling(7).mean()
    # Descarta os 6 primeiros dias, quando a média móvel ainda está indefinida
    diario = diario.iloc[6:]
    media_movel = media_movel.iloc[6:]

    payload = {
        "atualizado": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "periodo": {
            "inicio": kpis["periodo"][0].strftime("%d/%m/%Y"),
            "fim": kpis["periodo"][1].strftime("%d/%m/%Y"),
        },
        "resumo": {
            "receita": round(float(kpis["receita"]), 2),
            "receita_delta": round(float(kpis["receita_delta"]), 4),
            "pedidos": int(kpis["pedidos"]),
            "pedidos_delta": round(float(kpis["pedidos_delta"]), 4),
            "ticket": round(float(kpis["ticket"]), 2),
            "ticket_delta": round(float(kpis["ticket_delta"]), 4),
            "margem": round(float(kpis["margem"]), 4),
            "margem_delta": round(float(kpis["margem_delta"]), 4),
            "ult30": round(float(kpis["ult30"]), 2),
            "ult30_delta": round(float(kpis["ult30_delta"]), 4),
            "mes_referencia": kpis["mes_ref"].strftime("%b/%y"),
            "meta": round(float(kpis["mes_meta"]), 2),
            "atingimento": round(float(kpis["atingimento"]), 4),
        },
        "mensal": [
            {
                "mes": r["mes"].strftime("%b/%y"),
                "receita": round(float(r["receita"]), 2),
                "meta": round(float(r["meta"]), 2),
                "margem": float(r["margem"]),
            }
            for _, r in mensal.iterrows()
        ],
        "canal": soma_por("canal"),
        "regiao": soma_por("regiao"),
        "produtos": soma_por("produto"),
        "diario": [
            {
                "data": data.strftime("%d/%m"),
                "receita": round(float(valor), 2),
                "mm7": round(float(media_movel[data]), 2),
            }
            for data, valor in diario.items()
        ],
    }

    destino = PASTA_APP_DADOS / "kpis.json"
    destino.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    return destino


# ---------------------------------------------------------------------------
# 6) MAIN
# ---------------------------------------------------------------------------
def main():
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    print("Gerando dados simulados...")
    df = gerar_dados()
    df.to_csv(PASTA_DADOS / "vendas.csv", index=False, encoding="utf-8-sig")

    print(f"  {len(df):,} pedidos · {df['data'].min():%d/%m/%Y} a {df['data'].max():%d/%m/%Y}"
          .replace(",", "."))

    print("Calculando KPIs...")
    kpis = calcular_kpis(df)

    print("Montando gráficos (claro + escuro)...")
    figuras = {}
    for tema in ("claro", "escuro"):
        aplicar_tema(tema)
        figuras[tema] = {
            "g-receita": grafico_receita_meta(kpis),
            "g-canal": grafico_canal(df),
            "g-produtos": grafico_produtos(df),
            "g-regioes": grafico_regioes(df),
            "g-diario": grafico_diario(df),
            "g-margem": figura_margem(df),
        }

    html = montar_html(kpis, figuras)
    pasta_antiga = RAIZ_ANTIGO
    pasta_antiga.mkdir(exist_ok=True)
    saida = pasta_antiga / "dashboard.html"
    saida.write_text(html, encoding="utf-8")
    json_react = exportar_json_react(df, kpis)

    # Resumo no console
    print("\n=== RESUMO (últimos 12 meses) ===")
    print(f"Receita.......: {formatar_brl(kpis['receita'])} ({kpis['receita_delta']:+.1%})")
    print(f"Pedidos.......: {formatar_num(kpis['pedidos'])} ({kpis['pedidos_delta']:+.1%})")
    print(f"Ticket médio..: {formatar_brl(kpis['ticket'])} ({kpis['ticket_delta']:+.1%})")
    print(f"Margem bruta..: {kpis['margem']:.1%} ({kpis['margem_delta']*100:+.1f} p.p.)")
    print(f"\nArquivos gerados:")
    print(f"  {saida}")
    print(f"  {PASTA_DADOS / 'vendas.csv'}")
    print(f"  {json_react}  (usado pelo app React)")


if __name__ == "__main__":
    main()
