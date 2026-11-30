"""
Dashboard do Instituto Ubuntu no layout de grade do painel de referência
(filtros no topo, cabeçalho, ranking em barras, áreas com média, KPIs com variação),
em tema claro com tons de azul e cinza.
Uso no app.py:  from painel_modelo import render_dashboard
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

AZUL_ESC, AZUL, AZUL_MED, AZUL_CLARO = "#1B3F6B", "#2F6FB5", "#5B8DB8", "#9EC5EC"
TEXTO = "#2B3A4A"
VERDE, VERMELHO = "#2E8B6E", "#B5524B"
PALETA = ["#1B3F6B", "#2F6FB5", "#5B8DB8", "#9EC5EC", "#7A8797", "#B9CFE6", "#4C7FA8", "#CBD3DD"]
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
CAP_DIARIA = 8  # mesmo parâmetro usado no app.py

# Filtros em pílulas: a opção escolhida fica preenchida, as demais ficam em branco com borda azul.
FILTROS_CSS = f"""
<style>
div[data-testid="stRadio"] > label p {{font-weight:600;color:{AZUL_ESC};font-size:.95rem;}}
div[data-testid="stRadio"] div[role="radiogroup"] {{flex-wrap:wrap;gap:8px;}}
div[data-testid="stRadio"] div[role="radiogroup"] > label {{
    background:#FFFFFF;border:1px solid {AZUL_MED};border-radius:999px;
    padding:6px 14px;margin:0;cursor:pointer;}}
div[data-testid="stRadio"] div[role="radiogroup"] > label p {{color:{TEXTO};font-weight:500;}}
div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
    background:{AZUL_ESC};border-color:{AZUL_ESC};}}
div[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) p {{
    color:#FFFFFF;font-weight:700;}}
div[data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child {{display:none;}}
</style>
"""


# ----------------------------------------------------------------- utilitários
def fmt_int(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def pct(x) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.1f}%".replace(".", ",")


def card(rotulo, valor, sub="", delta=None, unidade="%", inverter=False):
    """Card KPI. Variação verde quando é 'bom'; inverter=True para indicadores em que menor é melhor."""
    extra = ""
    if delta is not None and pd.notna(delta):
        if abs(delta) < 0.05:
            extra = ('<div style="color:#6B7A8C;font-weight:600;margin-top:4px">'
                     '● sem variação vs. base total</div>')
        else:
            bom = (delta >= 0) != inverter
            cor = VERDE if bom else VERMELHO
            seta = "▲" if delta >= 0 else "▼"
            extra = (f'<div style="color:{cor};font-weight:600;margin-top:4px">'
                     f'{seta} {abs(delta):.1f}{unidade} vs. base total</div>')
    return (f'<div class="card"><div class="kpi-label">{rotulo}</div>'
            f'<div class="kpi-valor">{valor}</div>{extra}<div class="kpi-sub">{sub}</div></div>')


def caixa_fig(fig, titulo: str, altura: int = 300):
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=AZUL_ESC)),
        template="plotly_white", height=altura, margin=dict(l=10, r=10, t=50, b=10),
        paper_bgcolor="white", plot_bgcolor="white", font_color=TEXTO,
        legend_title_text="", legend=dict(orientation="h", y=-0.2))
    return fig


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

    meses_disp = sorted(base["data_consulta"].dt.month.unique())
    especs = sorted(base["especialidade"].dropna().unique())

    # filtros no topo, em largura total
    st.markdown(FILTROS_CSS, unsafe_allow_html=True)
    with st.container(border=True):
        mes_op = st.radio("Escolha o mês", ["Ano todo"] + [MESES[m - 1] for m in meses_disp],
                          horizontal=True, key="dash_mes")
        esp_op = st.radio("Escolha a especialidade", ["Todas"] + list(especs),
                          horizontal=True, key="dash_esp")

    f = base
    if mes_op != "Ano todo":
        f = f[f["data_consulta"].dt.month == MESES.index(mes_op) + 1]
    if esp_op != "Todas":
        f = f[f["especialidade"] == esp_op]

    if f.empty:
        st.info("Nenhum registro para o filtro selecionado.")
        return

    ref = indicadores(base)
    ind = indicadores(f)
    d_comp = (ind["comp_pct"] - ref["comp_pct"]) * 100
    d_abs = (ind["abs_pct"] - ref["abs_pct"]) * 100
    d_ocup = (ind["ocup"] - ref["ocup"]) * 100
    d_espera = (ind["espera"] - ref["espera"]) / ref["espera"] * 100
    # sem filtro, o indicador é a própria base: não há o que comparar
    if mes_op == "Ano todo" and esp_op == "Todas":
        d_comp = d_abs = d_ocup = d_espera = None

    # linha 1: cabeçalho | ranking de médicos
    r1 = st.columns([1, 2.2])
    with r1[0]:
        st.markdown(
            f'<div class="card" style="background:linear-gradient(160deg,{AZUL_ESC},{AZUL});'
            f'color:#fff;border:none">'
            f'<div style="font-size:.8rem;opacity:.85;letter-spacing:.06em">INSTITUTO UBUNTU</div>'
            f'<div style="font-size:1.5rem;font-weight:600;margin-top:6px">Painel de Atendimento</div>'
            f'<div style="font-size:.85rem;opacity:.85;margin-top:12px">'
            f'{fmt_int(len(f))} registros no filtro atual</div></div>',
            unsafe_allow_html=True)
    with r1[1], st.container(border=True):
        med = (f.groupby("medico")["status"].apply(lambda s: (s == "Compareceu").sum())
               .reset_index(name="consultas").sort_values("consultas"))
        fig = px.bar(med, x="consultas", y="medico", orientation="h", text="consultas",
                     color_discrete_sequence=[AZUL])
        fig.update_yaxes(automargin=True, tickfont=dict(size=11))
        st.plotly_chart(caixa_fig(fig, "Top médicos por consultas realizadas", 320),
                        use_container_width=True)

    # linha 2: média diária | comparecimento e absenteísmo | espera e ocupação
    r2 = st.columns([2, 1, 1])
    n_meses = max(f["data_consulta"].dt.to_period("M").nunique(), 1)
    diario = f.groupby(f["data_consulta"].dt.day).size() / n_meses
    media = diario.mean()
    with r2[0], st.container(border=True):
        fig = go.Figure(go.Scatter(x=diario.index, y=diario.values, mode="lines", fill="tozeroy",
                                   line=dict(color=AZUL, width=2), fillcolor="rgba(158,197,236,.45)",
                                   name="Atendimentos"))
        fig.add_hline(y=media, line_dash="dot", line_color=AZUL_ESC,
                      annotation_text=f"Média: {media:.1f}".replace(".", ","))
        st.plotly_chart(caixa_fig(fig, "Atendimentos médios por dia do mês"), use_container_width=True)
    with r2[1]:
        st.markdown(card("Comparecimento", pct(ind["comp_pct"]),
                         f"{fmt_int(ind['comp'])} consultas realizadas", d_comp, " p.p."),
                    unsafe_allow_html=True)
        st.markdown(card("Absenteísmo", pct(ind["abs_pct"]), "faltas ÷ (comparecimentos + faltas)",
                         d_abs, " p.p.", inverter=True), unsafe_allow_html=True)
    with r2[2]:
        st.markdown(card("Tempo médio de espera", f"{ind['espera']:.1f} dias".replace(".", ","),
                         "agendamento → consulta", d_espera, "%", inverter=True),
                    unsafe_allow_html=True)
        st.markdown(card("Taxa de ocupação", pct(ind["ocup"]),
                         f"{CAP_DIARIA} horários por médico/dia útil", d_ocup, " p.p."),
                    unsafe_allow_html=True)

    # linha 3: evolução por especialidade | canal | total
    r3 = st.columns([2, 1, 1])
    lin = f.groupby(["mes", "especialidade"]).size().reset_index(name="atendimentos")
    with r3[0], st.container(border=True):
        fig = px.line(lin, x="mes", y="atendimentos", color="especialidade",
                      color_discrete_sequence=PALETA)
        st.plotly_chart(caixa_fig(fig, "Atendimentos por especialidade ao longo do período", 320),
                        use_container_width=True)
    with r3[1], st.container(border=True):
        cn = f["canal_agendamento"].value_counts()
        fig = px.pie(names=cn.index, values=cn.values, hole=.6, color_discrete_sequence=PALETA)
        fig.update_traces(textinfo="percent")
        st.plotly_chart(caixa_fig(fig, "Canal de agendamento", 320), use_container_width=True)
    with r3[2]:
        st.markdown(card("Consultas realizadas", fmt_int(ind["comp"]),
                         f"de {fmt_int(ind['total'])} agendamentos no filtro"), unsafe_allow_html=True)
        st.markdown(card("Duração média da consulta", f"{ind['duracao']:.0f} min",
                         "consultas com comparecimento"), unsafe_allow_html=True)

    # linha 4: status | produção mensal | tempos
    r4 = st.columns([1, 2, 1])
    with r4[0], st.container(border=True):
        sc = f["status"].value_counts()
        fig = px.pie(names=sc.index, values=sc.values, hole=.6, color_discrete_sequence=PALETA)
        fig.update_traces(textinfo="percent")
        st.plotly_chart(caixa_fig(fig, "Distribuição por status", 280), use_container_width=True)
    with r4[1], st.container(border=True):
        mensal = f.groupby("mes").agg(
            agendados=("status", "size"),
            comparecimentos=("status", lambda s: (s == "Compareceu").sum())).reset_index()
        fig = go.Figure()
        fig.add_trace(go.Bar(x=mensal["mes"], y=mensal["agendados"], name="Agendados",
                             marker_color=AZUL_CLARO))
        fig.add_trace(go.Bar(x=mensal["mes"], y=mensal["comparecimentos"], name="Comparecimentos",
                             marker_color=AZUL_ESC))
        fig.update_layout(barmode="group")
        st.plotly_chart(caixa_fig(fig, "Produção mensal", 280), use_container_width=True)
    with r4[2]:
        st.markdown(card("Tempo médio de agendamento", f"{ind['agend']:.1f} dias".replace(".", ","),
                         "solicitação → agendamento"), unsafe_allow_html=True)
        st.markdown(card("Cancelamentos", pct(ind["cancel"] / max(ind["total"], 1)),
                         f"{fmt_int(ind['cancel'])} registros"), unsafe_allow_html=True)

    # ranking detalhado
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
    compacta = ["medico", "agendados", "comparecimento_%", "absenteismo_%"]
    st.dataframe(rk[compacta], use_container_width=True, hide_index=True)
    with st.expander("Ver todas as colunas"):
        st.dataframe(rk, use_container_width=True, hide_index=True)
