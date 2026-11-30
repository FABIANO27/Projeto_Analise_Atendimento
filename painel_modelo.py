"""
Dashboard do Instituto Ubuntu · paleta verde e cinzas, pensado para celular.
- Barra de filtros fixa no topo: o filtro aplicado fica sempre visível ao rolar
- Filtros em pílulas dentro de um painel (botão "Filtros")
- Indicadores em grade responsiva e gráficos empilhados no celular
Uso no app.py:  from painel_modelo import render_dashboard
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

VERDE_ESC = "#0B4F3C"      # verde escuro
VERDE_MED = "#2E8B63"      # verde médio
VERDE_CLARO = "#6FBF9A"    # verde claro médio
ESMERALDA = "#1E9E6A"      # esmeralda (variação positiva)
CINZA_FUNDO = "#F4F6F5"
CINZA_BORDA = "#DDE3E0"
TEXTO = "#1F2D2A"
TEXTO_SUAVE = "#6B7A76"
VERMELHO = "#B4533C"
PALETA = [VERDE_ESC, VERDE_MED, VERDE_CLARO, "#50C878", "#7A8A85", "#B9D9C9", "#3E6F5E", "#CFD8D4"]
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
CAP_DIARIA = 8  # mesmo parâmetro usado no app.py
CFG = {"displayModeBar": False}  # sem barra de ferramentas do Plotly no celular

CSS = f"""
<style>
/* barra de filtros fixa no topo */
div[data-testid="stVerticalBlockBorderWrapper"]:has(#barra-filtros) {{
    position: sticky; top: 60px; z-index: 999;
    background: {CINZA_FUNDO};
    box-shadow: 0 4px 10px rgba(11,79,60,.10);
}}
#barra-filtros {{ display: none; }}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#barra-filtros) div[data-testid="stVerticalBlock"] {{ gap: .25rem; }}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#barra-filtros) div[data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; align-items: center; gap: 8px; }}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#barra-filtros) div[data-testid="stHorizontalBlock"] > div {{ min-width: 0 !important; flex: 1 1 0 !important; width: auto !important; }}
div[data-testid="stVerticalBlockBorderWrapper"]:has(#barra-filtros) div[data-testid="stHorizontalBlock"] > div:last-child {{ flex: 0 0 auto !important; }}

/* filtros em pílulas */
div[data-testid="stRadio"] > label p {{ font-weight:600; color:{VERDE_ESC}; font-size:.9rem; }}
div[data-testid="stRadio"] div[role="radiogroup"] {{ flex-wrap:wrap; gap:6px; }}
div[data-testid="stRadio"] div[role="radiogroup"] > label {{
    background:#fff; border:1px solid {VERDE_CLARO}; border-radius:999px;
    padding:5px 12px; margin:0; }}
div[data-testid="stRadio"] div[role="radiogroup"] > label p {{ color:{TEXTO}; font-weight:500; font-size:.88rem; }}
div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
    background:{VERDE_ESC}; border-color:{VERDE_ESC}; }}
div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) p {{
    color:#fff; font-weight:700; }}
div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child {{ display:none; }}

/* cabeçalho, cards e títulos */
.hero {{ background:linear-gradient(135deg,{VERDE_ESC},{VERDE_MED}); color:#fff;
        border-radius:12px; padding:12px 16px; margin:4px 0 10px 0; }}
.kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:10px; }}
.card {{ background:#fff; border:1px solid {CINZA_BORDA}; border-radius:12px; padding:12px 14px; }}
.kpi-label {{ font-size:.68rem; color:{TEXTO_SUAVE}; text-transform:uppercase; letter-spacing:.04em; line-height:1.2; }}
.kpi-valor {{ font-size:1.45rem; font-weight:700; color:{VERDE_ESC}; line-height:1.25; margin-top:2px; }}
.kpi-sub {{ font-size:.7rem; color:{TEXTO_SUAVE}; margin-top:2px; }}
.kpi-delta {{ font-size:.75rem; font-weight:600; margin-top:4px; }}
.chart-title {{ font-weight:600; color:{VERDE_ESC}; font-size:.95rem; margin:0 0 2px 0; }}
.resumo-filtro {{ font-size:.8rem; color:{TEXTO}; line-height:1.2; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
</style>
"""


# ----------------------------------------------------------------- utilitários
def fmt_int(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def pct(x) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.1f}%".replace(".", ",")


def num(x, un="") -> str:
    return "—" if pd.isna(x) else f"{x:.1f}{un}".replace(".", ",")


def kpi_html(rotulo, valor, sub="", delta=None, unidade="%", inverter=False) -> str:
    """Card KPI. Variação verde (esmeralda) quando é 'bom'; inverter=True para menor = melhor."""
    extra = ""
    if delta is not None and pd.notna(delta):
        if abs(delta) < 0.05:
            extra = f'<div class="kpi-delta" style="color:{TEXTO_SUAVE}">● sem variação</div>'
        else:
            bom = (delta >= 0) != inverter
            cor = ESMERALDA if bom else VERMELHO
            seta = "▲" if delta >= 0 else "▼"
            extra = (f'<div class="kpi-delta" style="color:{cor}">'
                     f'{seta} {abs(delta):.1f}{unidade} vs. base</div>')
    return (f'<div class="card"><div class="kpi-label">{rotulo}</div>'
            f'<div class="kpi-valor">{valor}</div>{extra}<div class="kpi-sub">{sub}</div></div>')


def titulo(texto: str):
    st.markdown(f'<p class="chart-title">{texto}</p>', unsafe_allow_html=True)


def grafico(fig, altura: int = 280):
    fig.update_layout(template="plotly_white", height=altura, margin=dict(l=8, r=8, t=8, b=8),
                      paper_bgcolor="white", plot_bgcolor="white", font=dict(color="#000000", size=11),
                      legend=dict(orientation="h", y=-0.25, title=None), legend_title_text="")
    fig.update_xaxes(tickfont=dict(color="#000000", size=11))
    fig.update_yaxes(tickfont=dict(color="#000000", size=11))
    return fig


def donut(serie: pd.Series):
    fig = px.pie(names=serie.index, values=serie.values, hole=.62, color_discrete_sequence=PALETA)
    fig.update_traces(texttemplate="<b>%{percent}</b>", textposition="outside",
                      textfont=dict(color="#000000", size=12))
    return grafico(fig, 240)


def indicadores(df: pd.DataFrame) -> dict:
    total = len(df)
    cancel = int((df["status"] == "Cancelado").sum())
    comp = int((df["status"] == "Compareceu").sum())
    faltas = int((df["status"] == "Faltou").sum())
    realizados = max(comp + faltas, 1)          # comparecimentos + faltas
    validos = max(total - cancel, 1)
    dias = max(len(pd.bdate_range(df["data_consulta"].min(), df["data_consulta"].max())), 1)
    cap = max(df["medico"].nunique() * dias * CAP_DIARIA, 1)
    return dict(total=total, cancel=cancel, comp=comp,
                comp_pct=comp / realizados, abs_pct=faltas / realizados,
                ocup=validos / cap, espera=df["dias_espera"].mean(),
                agend=df["dias_agendamento"].mean(), duracao=df["duracao_min"].mean())


# ----------------------------------------------------------------- dashboard
def render_dashboard(base: pd.DataFrame):
    if base.empty:
        st.warning("A base padronizada está vazia.")
        return

    st.markdown(CSS, unsafe_allow_html=True)
    meses_disp = sorted(base["data_consulta"].dt.month.unique())
    especs = sorted(base["especialidade"].dropna().unique())

    # ---- barra fixa: resumo do filtro + botão que abre os filtros
    with st.container(border=True):
        st.markdown('<div id="barra-filtros"></div>', unsafe_allow_html=True)
        c_resumo, c_botao = st.columns([3, 1])
        with c_botao.popover("Filtros ⚙"):
            mes_op = st.radio("Escolha o mês", ["Ano todo"] + [MESES[m - 1] for m in meses_disp],
                              horizontal=True, key="dash_mes")
            esp_op = st.radio("Escolha a especialidade", ["Todas"] + list(especs),
                              horizontal=True, key="dash_esp")

    f = base
    if mes_op != "Ano todo":
        f = f[f["data_consulta"].dt.month == MESES.index(mes_op) + 1]
    if esp_op != "Todas":
        f = f[f["especialidade"] == esp_op]

    esp_txt = "Todas as especialidades" if esp_op == "Todas" else esp_op
    c_resumo.markdown(f'<div class="resumo-filtro"><b>{mes_op}</b> · {esp_txt} · '
                      f'{fmt_int(len(f))} reg.</div>', unsafe_allow_html=True)

    if f.empty:
        st.info("Nenhum registro para o filtro selecionado.")
        return

    ref = indicadores(base)
    ind = indicadores(f)
    d_comp = (ind["comp_pct"] - ref["comp_pct"]) * 100
    d_abs = (ind["abs_pct"] - ref["abs_pct"]) * 100
    d_ocup = (ind["ocup"] - ref["ocup"]) * 100
    d_espera = (ind["espera"] - ref["espera"]) / ref["espera"] * 100
    if mes_op == "Ano todo" and esp_op == "Todas":   # sem filtro: não há o que comparar
        d_comp = d_abs = d_ocup = d_espera = None

    # ---- cabeçalho
    st.markdown('<div class="hero"><div style="font-size:.68rem;letter-spacing:.08em;opacity:.85">'
                'INSTITUTO UBUNTU</div><div style="font-size:1.2rem;font-weight:700">'
                'Painel de Atendimento</div></div>', unsafe_allow_html=True)

    # ---- indicadores em grade
    grade = "".join([
        kpi_html("Consultas realizadas", fmt_int(ind["comp"]), f"de {fmt_int(ind['total'])} agendamentos"),
        kpi_html("Comparecimento", pct(ind["comp_pct"]), "sobre realizadas", d_comp, " p.p."),
        kpi_html("Absenteísmo", pct(ind["abs_pct"]), "faltas ÷ realizadas", d_abs, " p.p.", inverter=True),
        kpi_html("Tempo de espera", num(ind["espera"], " dias"), "agendamento → consulta",
                 d_espera, "%", inverter=True),
        kpi_html("Taxa de ocupação", pct(ind["ocup"]), f"{CAP_DIARIA} horários/médico/dia útil",
                 d_ocup, " p.p."),
        kpi_html("Agendamento", num(ind["agend"], " dias"), "solicitação → agendamento"),
        kpi_html("Duração média", num(ind["duracao"], " min"), "consultas realizadas"),
        kpi_html("Cancelamentos", pct(ind["cancel"] / max(ind["total"], 1)),
                 f"{fmt_int(ind['cancel'])} registros"),
    ])
    st.markdown(f'<div class="kpi-grid">{grade}</div>', unsafe_allow_html=True)

    # ---- ranking de médicos
    with st.container(border=True):
        titulo("Top médicos · consultas realizadas")
        med = f.groupby("medico").agg(
            consultas=("status", lambda s: (s == "Compareceu").sum())).reset_index()
        fig = px.bar(med.sort_values("consultas"), x="consultas", y="medico", orientation="h",
                     text="consultas", color_discrete_sequence=[VERDE_CLARO])
        fig.update_yaxes(automargin=True, tickfont=dict(size=10, color="#000000"))
        fig.update_traces(texttemplate="<b>%{text}</b>", textposition="inside",
                          textfont=dict(color="#000000", size=12))
        st.plotly_chart(grafico(fig, 300), use_container_width=True, config=CFG)

    # ---- média diária
    n_meses = max(f["data_consulta"].dt.to_period("M").nunique(), 1)
    diario = f.groupby(f["data_consulta"].dt.day).size() / n_meses
    media = diario.mean()
    with st.container(border=True):
        titulo("Atendimentos médios por dia do mês")
        fig = go.Figure(go.Scatter(x=diario.index, y=diario.values, mode="lines", fill="tozeroy",
                                   line=dict(color=VERDE_MED, width=2),
                                   fillcolor="rgba(111,191,154,.30)", name="Atendimentos"))
        fig.add_hline(y=media, line_dash="dot", line_color=VERDE_ESC,
                      annotation_text=f"<b>Média: {media:.1f}</b>".replace(".", ","),
                      annotation_font=dict(color="#000000", size=12))
        st.plotly_chart(grafico(fig, 260), use_container_width=True, config=CFG)

    # ---- especialidades ao longo do período
    with st.container(border=True):
        titulo("Atendimentos por especialidade")
        lin = f.groupby(["mes", "especialidade"]).size().reset_index(name="atendimentos")
        fig = px.line(lin, x="mes", y="atendimentos", color="especialidade",
                      color_discrete_sequence=PALETA)
        st.plotly_chart(grafico(fig, 300), use_container_width=True, config=CFG)

    # ---- canal e status
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        titulo("Canal de agendamento")
        st.plotly_chart(donut(f["canal_agendamento"].value_counts()), use_container_width=True, config=CFG)
    with c2, st.container(border=True):
        titulo("Status das consultas")
        st.plotly_chart(donut(f["status"].value_counts()), use_container_width=True, config=CFG)

    # ---- produção mensal
    with st.container(border=True):
        titulo("Produção mensal")
        mensal = f.groupby("mes").agg(
            agendados=("status", "size"),
            comparecimentos=("status", lambda s: (s == "Compareceu").sum())).reset_index()
        fig = go.Figure()
        fig.add_trace(go.Bar(x=mensal["mes"], y=mensal["agendados"], name="Agendados",
                             marker_color=VERDE_CLARO))
        fig.add_trace(go.Bar(x=mensal["mes"], y=mensal["comparecimentos"], name="Comparecimentos",
                             marker_color=VERDE_ESC))
        fig.update_layout(barmode="group")
        st.plotly_chart(grafico(fig, 280), use_container_width=True, config=CFG)

    # ---- desempenho por médico
    st.markdown("#### Desempenho por médico")
    rk = f.groupby(["medico", "especialidade"]).agg(
        agendados=("status", "size"),
        comparecimentos=("status", lambda s: (s == "Compareceu").sum()),
        faltas=("status", lambda s: (s == "Faltou").sum()),
        cancelamentos=("status", lambda s: (s == "Cancelado").sum()),
        espera_media_dias=("dias_espera", "mean"),
        duracao_media_min=("duracao_min", "mean"),
    ).reset_index()
    realizados = (rk["comparecimentos"] + rk["faltas"]).clip(lower=1)
    rk["comparecimento_%"] = rk["comparecimentos"] / realizados * 100
    rk["absenteismo_%"] = rk["faltas"] / realizados * 100
    rk = rk.sort_values("agendados", ascending=False).round(1)
    st.dataframe(rk[["medico", "agendados", "comparecimento_%", "absenteismo_%"]],
                 use_container_width=True, hide_index=True)
    with st.expander("Ver todas as colunas"):
        st.dataframe(rk, use_container_width=True, hide_index=True)
