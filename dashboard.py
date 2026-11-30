"""
Dashboard do Instituto Ubuntu (Streamlit + Plotly + pandas).

Pensado para celular:
- filtros em painel recolhível no topo, dentro de um bloco fixo ao rolar (ver estilo.py)
- indicadores em pares, que empilham automaticamente no celular
- gráficos com altura fixa, legenda abaixo e sem barra de ferramentas

Regra das médias: o denominador conta só dias úteis até a data de referência (hoje).
Datas futuras da base (agendamentos) não entram no cálculo.

Modos:
- Período: média por dia útil, média por dia do mês, produção e desempenho
- Dia específico: total do dia, status e produção por médico

Uso no app.py:  from dashboard import render_dashboard
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from calculos import dias_uteis, media_por_dia_do_mes, media_por_dia_util, realizadas

VERDE_ESC, VERDE_MED, VERDE_CLARO = "#0B4F3C", "#2E8B63", "#6FBF9A"
PALETA = [VERDE_ESC, VERDE_MED, VERDE_CLARO, "#50C878", "#7A8A85", "#B9D9C9", "#3E6F5E", "#CFD8D4"]
CAP_DIARIA = 8                    # horários de consulta por médico por dia útil
CFG = {"displayModeBar": False}   # sem barra de ferramentas do Plotly
MODO_PERIODO, MODO_DIA = "Período", "Dia específico"
HOJE_PADRAO = pd.Timestamp("2026-11-30")


# ----------------------------------------------------------------- formatação pt-BR
def fmt_int(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def fmt_pct(x) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.1f}%".replace(".", ",")


def fmt_num(x, sufixo: str = "") -> str:
    return "—" if pd.isna(x) else f"{x:.1f}{sufixo}".replace(".", ",")


def data_br(ts) -> str:
    return pd.Timestamp(ts).strftime("%d/%m/%Y")


# ----------------------------------------------------------------- gráficos
def grafico(fig, altura: int = 260):
    fig.update_layout(
        template="plotly_white", height=altura,
        margin=dict(l=4, r=4, t=8, b=4),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(size=12, color="#1F2D2A"),
        legend=dict(orientation="h", y=-0.2, x=0, title=None),
    )
    return fig


def mostrar(fig):
    st.plotly_chart(fig, use_container_width=True, config=CFG)


def rosca(serie: pd.Series, altura: int = 240):
    fig = px.pie(names=serie.index, values=serie.values, hole=0.6, color_discrete_sequence=PALETA)
    fig.update_traces(textinfo="percent", textposition="inside", textfont=dict(color="#FFFFFF", size=12))
    return grafico(fig, altura)


def barras_horizontais(df: pd.DataFrame, categoria: str, valor: str, altura: int):
    df = df.sort_values(valor)
    fig = px.bar(df, x=valor, y=categoria, orientation="h", text=valor,
                 color_discrete_sequence=[VERDE_CLARO])
    fig.update_traces(texttemplate="<b>%{text}</b>", textposition="inside",
                      textfont=dict(color="#000000", size=12))
    fig.update_yaxes(automargin=True, title=None)
    fig.update_xaxes(title=None)
    return grafico(fig, altura)


# ----------------------------------------------------------------- filtros
def filtros(base: pd.DataFrame, dmin, dmax):
    """Filtros dentro de um painel recolhível. Retorna os valores escolhidos."""
    with st.popover("⚙️ Filtros"):
        modo = st.radio("Visão", [MODO_PERIODO, MODO_DIA], horizontal=True, key="fl_modo")
        if modo == MODO_DIA:
            dia = st.date_input("Dia", value=dmax, min_value=dmin, max_value=dmax, key="fl_dia")
            ini = fim = pd.Timestamp(dia)
        else:
            per = st.date_input("Período", value=(dmin, dmax), min_value=dmin, max_value=dmax,
                                key="fl_periodo")
            if isinstance(per, (tuple, list)) and len(per) == 2:
                ini, fim = pd.Timestamp(per[0]), pd.Timestamp(per[1])
            else:  # usuário escolheu só a data inicial
                ini, fim = pd.Timestamp(dmin), pd.Timestamp(dmax)

        esp = st.multiselect("Especialidade", sorted(base["especialidade"].dropna().unique()), key="fl_esp")
        med = st.multiselect("Médico", sorted(base["medico"].dropna().unique()), key="fl_med")
        canal = st.multiselect("Canal de agendamento", sorted(base["canal_agendamento"].dropna().unique()),
                               key="fl_canal")
    return modo, ini, fim, esp, med, canal


def aplicar(base: pd.DataFrame, ini, fim, esp, med, canal) -> pd.DataFrame:
    datas = base["data_consulta"].dt.normalize()
    f = base[(datas >= ini) & (datas <= fim)]
    if esp:
        f = f[f["especialidade"].isin(esp)]
    if med:
        f = f[f["medico"].isin(med)]
    if canal:
        f = f[f["canal_agendamento"].isin(canal)]
    return f


# ----------------------------------------------------------------- indicadores
def indicadores(f: pd.DataFrame, ini, fim_util) -> dict:
    """fim_util: última data já transcorrida, usada nos dias úteis do denominador."""
    total = len(f)
    cont = f["status"].value_counts()
    comp = int(cont.get("Compareceu", 0))
    faltas = int(cont.get("Faltou", 0))
    cancel = int(cont.get("Cancelado", 0))
    validos = max(total - cancel, 1)                                  # agendados − cancelados
    capacidade = max(f["medico"].nunique() * len(dias_uteis(ini, fim_util)) * CAP_DIARIA, 1)
    return {
        "total": total, "comp": comp, "faltas": faltas, "cancel": cancel,
        "comparecimento": comp / max(comp + faltas, 1),               # sobre realizadas
        "absenteismo": faltas / validos,                               # faltas ÷ (agendados − cancelados)
        "ocupacao": validos / capacidade,
        "espera": f["dias_espera"].mean(),
        "agendamento": f["dias_agendamento"].mean(),
        "duracao": f["duracao_min"].mean(),
        "cancelamentos": cancel / max(total, 1),
    }


def kpis(ind: dict):
    """Indicadores em pares. No celular, cada par empilha automaticamente."""
    c = st.columns(2)
    c[0].metric("Consultas realizadas", fmt_int(ind["comp"]),
                f"de {fmt_int(ind['total'])} agendamentos", delta_color="off")
    c[1].metric("Comparecimento", fmt_pct(ind["comparecimento"]),
                "sobre realizadas", delta_color="off")

    c = st.columns(2)
    c[0].metric("Absenteísmo", fmt_pct(ind["absenteismo"]),
                "faltas ÷ (agendados − cancelados)", delta_color="off")
    c[1].metric("Taxa de ocupação", fmt_pct(ind["ocupacao"]),
                f"{CAP_DIARIA} horários/médico/dia útil", delta_color="off")

    c = st.columns(2)
    c[0].metric("Tempo de espera", fmt_num(ind["espera"], " dias"),
                "agendamento → consulta", delta_color="off")
    c[1].metric("Agendamento", fmt_num(ind["agendamento"], " dias"),
                "solicitação → agendamento", delta_color="off")

    c = st.columns(2)
    c[0].metric("Duração média", fmt_num(ind["duracao"], " min"),
                "consultas realizadas", delta_color="off")
    c[1].metric("Cancelamentos", fmt_pct(ind["cancelamentos"]),
                f"{fmt_int(ind['cancel'])} registros", delta_color="off")


def resumo(f: pd.DataFrame, chave: str) -> pd.DataFrame:
    g = f.groupby(chave).agg(
        agendados=("status", "size"),
        realizadas=("status", lambda s: (s == "Compareceu").sum()),
        faltas=("status", lambda s: (s == "Faltou").sum()),
        cancelados=("status", lambda s: (s == "Cancelado").sum()),
    ).reset_index()
    g["comparecimento"] = g["realizadas"] / (g["realizadas"] + g["faltas"]).clip(lower=1) * 100
    g["absenteismo"] = g["faltas"] / (g["agendados"] - g["cancelados"]).clip(lower=1) * 100
    return g.round(1)


def tabela(df: pd.DataFrame, rotulo_chave: str):
    st.dataframe(
        df.sort_values("agendados", ascending=False),
        hide_index=True,
        use_container_width=True,
        column_config={
            "medico": st.column_config.TextColumn(rotulo_chave),
            "especialidade": st.column_config.TextColumn(rotulo_chave),
            "agendados": st.column_config.NumberColumn("Agendados"),
            "realizadas": st.column_config.NumberColumn("Realizadas"),
            "comparecimento": st.column_config.NumberColumn("Comparec.", format="%.1f%%"),
            "absenteismo": st.column_config.NumberColumn("Absenteísmo", format="%.1f%%"),
        },
    )


# ----------------------------------------------------------------- modo período
def render_periodo(f: pd.DataFrame, ini, fim_util, ind: dict):
    dias = len(dias_uteis(ini, fim_util))
    datas_real = realizadas(f)
    media = media_por_dia_util(datas_real, ini, fim_util)

    st.metric("Média de atendimentos por dia útil", fmt_num(media),
              f"{fmt_int(ind['comp'])} realizadas ÷ {dias} dias úteis", delta_color="off")
    kpis(ind)

    with st.container(border=True):
        st.markdown("**Média por dia do mês**")
        serie = media_por_dia_do_mes(datas_real, ini, fim_util)
        fig = go.Figure(go.Scatter(
            x=serie.index, y=serie.values, mode="lines", fill="tozeroy",
            line=dict(color=VERDE_MED, width=2), fillcolor="rgba(111,191,154,.30)",
            name="Média do dia",
        ))
        fig.add_hline(y=media, line_dash="dot", line_color=VERDE_ESC,
                      annotation_text=f"Média {fmt_num(media)}", annotation_position="top left")
        fig.update_xaxes(title=None, dtick=5, range=[1, 31])
        fig.update_yaxes(title=None)
        mostrar(grafico(fig, 260))

    f_mes = f.assign(mes=f["data_consulta"].dt.to_period("M").dt.to_timestamp())
    mensal = f_mes.groupby("mes").agg(
        agendados=("status", "size"),
        realizadas=("status", lambda s: (s == "Compareceu").sum()),
    ).reset_index()
    with st.container(border=True):
        st.markdown("**Produção mensal**")
        fig = go.Figure([
            go.Bar(x=mensal["mes"], y=mensal["agendados"], name="Agendados", marker_color=VERDE_CLARO),
            go.Bar(x=mensal["mes"], y=mensal["realizadas"], name="Realizadas", marker_color=VERDE_ESC),
        ])
        fig.update_layout(barmode="group")
        fig.update_xaxes(title=None, tickformat="%b/%y", tickangle=-45)
        fig.update_yaxes(title=None)
        mostrar(grafico(fig, 280))

    with st.container(border=True):
        st.markdown("**Top médicos · consultas realizadas**")
        top = f[f["status"] == "Compareceu"].groupby("medico").size().reset_index(name="realizadas")
        mostrar(barras_horizontais(top, "medico", "realizadas", 320))

    with st.container(border=True):
        st.markdown("**Absenteísmo por especialidade**")
        esp = resumo(f, "especialidade").sort_values("absenteismo")
        fig = px.bar(esp, x="absenteismo", y="especialidade", orientation="h",
                     color_discrete_sequence=[VERDE_MED])
        fig.update_xaxes(title=None, ticksuffix="%")
        fig.update_yaxes(title=None, automargin=True)
        mostrar(grafico(fig, 300))

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Canal de agendamento**")
        mostrar(rosca(f["canal_agendamento"].value_counts()))
    with c2, st.container(border=True):
        st.markdown("**Status das consultas**")
        mostrar(rosca(f["status"].value_counts()))

    st.markdown("#### Desempenho por médico")
    tabela(resumo(f, "medico"), "Médico")
    with st.expander("Desempenho por especialidade"):
        tabela(resumo(f, "especialidade"), "Especialidade")


# ----------------------------------------------------------------- modo dia específico
def render_dia(f: pd.DataFrame, dia, ind: dict):
    st.metric(f"Consultas realizadas em {data_br(dia)}", fmt_int(ind["comp"]),
              f"de {fmt_int(ind['total'])} agendamentos no dia", delta_color="off")
    kpis(ind)

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Status do dia**")
        mostrar(rosca(f["status"].value_counts()))
    with c2, st.container(border=True):
        st.markdown("**Canal de agendamento**")
        mostrar(rosca(f["canal_agendamento"].value_counts()))

    with st.container(border=True):
        st.markdown("**Consultas realizadas por médico no dia**")
        top = f[f["status"] == "Compareceu"].groupby("medico").size().reset_index(name="realizadas")
        if top.empty:
            st.info("Nenhuma consulta realizada neste dia.")
        else:
            mostrar(barras_horizontais(top, "medico", "realizadas", 300))

    st.markdown("#### Agenda do dia por médico")
    tabela(resumo(f, "medico"), "Médico")


# ----------------------------------------------------------------- entrada
def render_dashboard(base: pd.DataFrame, hoje: pd.Timestamp = HOJE_PADRAO):
    if base.empty:
        st.warning("A base padronizada está vazia.")
        return

    hoje = pd.Timestamp(hoje).normalize()
    dmin = base["data_consulta"].min().date()
    dmax = base["data_consulta"].max().date()

    # bloco fixo ao rolar: filtros + resumo do período
    with st.container(key="filtros_fixos"):
        modo, ini, fim, esp, med, canal = filtros(base, dmin, dmax)
        fim_util = min(fim, hoje)  # só dias já transcorridos entram nas médias

        texto = data_br(ini) if modo == MODO_DIA else f"{data_br(ini)} a {data_br(fim)}"
        extra = f" · médias até {data_br(fim_util)}" if modo == MODO_PERIODO and fim_util < fim else ""
        f = aplicar(base, ini, fim, esp, med, canal)
        st.caption(f"{texto} · {fmt_int(len(f))} registros{extra}")

    if modo == MODO_DIA and ini > hoje:
        st.info("Este dia ainda não aconteceu. Não há consultas realizadas para mostrar.")
        return
    if fim_util < ini or len(dias_uteis(ini, fim_util)) == 0:
        st.info("Sem dias úteis já transcorridos nesse período (fim de semana, feriado ou data futura).")
        return
    if f.empty:
        st.info("Nenhum registro para o filtro selecionado.")
        return

    ind = indicadores(f, ini, fim_util)
    if modo == MODO_DIA:
        render_dia(f, ini, ind)
    else:
        render_periodo(f, ini, fim_util, ind)
