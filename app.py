"""
Instituto Ubuntu · Painel de Atendimento
Execute com:  streamlit run app.py
"""
import io

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from painel_modelo import render_dashboard  # dashboard no layout de grade do modelo

st.set_page_config(page_title="Instituto Ubuntu · Atendimento", page_icon="🏥", layout="wide")

# ----------------------------------------------------------------- identidade visual
AZUL_ESC, AZUL, AZUL_MED, AZUL_CLARO = "#0B4F3C", "#2E8B63", "#6FBF9A", "#B9D9C9"
CINZA_FUNDO, CINZA_BORDA, TEXTO, TEXTO_SUAVE = "#F4F6F5", "#DDE3E0", "#1F2D2A", "#6B7A76"
PALETA = [AZUL_ESC, AZUL, AZUL_MED, AZUL_CLARO, "#7A8A85", "#CFD8D4"]

st.markdown(f"""
<style>
.stApp {{background:{CINZA_FUNDO};color:{TEXTO};}}
.block-container {{padding-top:1.5rem;}}
.card {{background:#fff;border:1px solid {CINZA_BORDA};border-radius:14px;padding:14px 18px;
       box-shadow:0 1px 3px rgba(27,63,107,.06);margin-bottom:12px;}}
.kpi-label {{font-size:.75rem;color:{TEXTO_SUAVE};text-transform:uppercase;letter-spacing:.05em;}}
.kpi-valor {{font-size:1.7rem;font-weight:600;color:{AZUL_ESC};line-height:1.2;}}
.kpi-sub {{font-size:.75rem;color:#8A97A8;}}
.cabecalho {{background:linear-gradient(90deg,{AZUL_ESC},{AZUL});color:#fff;
            border-radius:12px;padding:10px 14px;margin-bottom:8px;}}
.cabecalho h2 {{color:#fff;margin:0;font-size:1.25rem;}}
h1,h2,h3 {{color:{AZUL_ESC};}}
</style>""", unsafe_allow_html=True)

# ----------------------------------------------------------------- parâmetros
NAO_MAPEADO = "(não mapeado)"
CAP_DIARIA = 8  # horários de consulta por médico por dia útil
HOJE = pd.Timestamp("2026-11-28")  # data de referência dos dados

# Estrutura padronizada (base para o dashboard): campo -> rótulo para o usuário
CAMPOS = {
    "id_atendimento": "ID do atendimento",
    "data_solicitacao": "Data da solicitação",
    "data_agendamento": "Data do agendamento",
    "data_consulta": "Data da consulta",
    "status": "Status (compareceu, faltou...)",
    "medico": "Médico",
    "especialidade": "Especialidade",
    "canal_agendamento": "Canal de agendamento",
    "duracao_min": "Duração da consulta (min)",
}
STATUS_PADRAO = {"compar": "Compareceu", "falt": "Faltou", "cancel": "Cancelado",
                 "remarc": "Remarcado", "agend": "Agendado"}

# (médico fictício, especialidade, duração média em minutos)
MEDICOS = [
    ("Dra. Helena Duarte", "Cardiologia", 30),
    ("Dr. Rafael Nogueira", "Ortopedia", 25),
    ("Dra. Camila Azevedo", "Dermatologia", 20),
    ("Dr. Bruno Teixeira", "Clínica Geral", 18),
    ("Dra. Juliana Prado", "Pediatria", 22),
    ("Dr. Marcelo Vieira", "Neurologia", 35),
    ("Dra. Renata Lima", "Ginecologia", 24),
    ("Dr. Felipe Castro", "Oftalmologia", 15),
]
CANAIS = ["Telefone", "Site", "Aplicativo", "WhatsApp", "Presencial"]


# ----------------------------------------------------------------- base fictícia
@st.cache_data
def gerar_base_ficticia(n: int = 15000, seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(MEDICOS), n)
    nomes = np.array([m[0] for m in MEDICOS])[idx]
    especs = np.array([m[1] for m in MEDICOS])[idx]
    dur_base = np.array([m[2] for m in MEDICOS])[idx]

    solicitacao = pd.Series(pd.Timestamp("2025-12-01") + pd.to_timedelta(rng.integers(0, 362, n), unit="D"))
    agendamento = solicitacao + pd.to_timedelta(rng.integers(0, 6, n), unit="D")
    espera = rng.exponential(12, n).round().astype(int)
    consulta = agendamento + pd.to_timedelta(espera, unit="D")
    dow = consulta.dt.dayofweek
    consulta = consulta + pd.to_timedelta(np.where(dow >= 5, 7 - dow, 0), unit="D")  # empurra fds para segunda

    status = rng.choice(["Compareceu", "Faltou", "Cancelado", "Remarcado"], n,
                        p=[.72, .13, .08, .07]).astype(object)
    status[(consulta > HOJE).to_numpy()] = "Agendado"  # consultas após a data de referência
    canal = rng.choice(CANAIS, n, p=[.28, .18, .27, .17, .10])
    duracao = np.clip(np.round(rng.normal(dur_base, 6)), 10, 60).astype(float)
    duracao[status != "Compareceu"] = np.nan

    return pd.DataFrame({
        "id_atendimento": [f"IU-{i:06d}" for i in range(1, n + 1)],
        "data_solicitacao": solicitacao.values,
        "data_agendamento": agendamento.values,
        "data_consulta": consulta.values,
        "status": status,
        "medico": nomes,
        "especialidade": especs,
        "canal_agendamento": canal,
        "duracao_min": duracao,
    })


# ----------------------------------------------------------------- leitura e padronização
def ler_arquivo(arquivo) -> pd.DataFrame:
    nome = arquivo.name.lower()
    if nome.endswith(".csv"):
        try:
            df = pd.read_csv(arquivo, sep=None, engine="python", encoding="utf-8-sig")
        except UnicodeDecodeError:
            arquivo.seek(0)
            df = pd.read_csv(arquivo, sep=None, engine="python", encoding="latin-1")
    elif nome.endswith((".xlsx", ".xls")):
        df = pd.read_excel(arquivo)
    elif nome.endswith(".pdf"):
        import pdfplumber  # pip install pdfplumber
        tabelas = []
        with pdfplumber.open(arquivo) as pdf:
            for pagina in pdf.pages:
                for tab in pagina.extract_tables():
                    if tab and len(tab) > 1:
                        tabelas.append(pd.DataFrame(tab[1:], columns=tab[0]))
        if not tabelas:
            raise ValueError("nenhuma tabela encontrada no PDF")
        df = pd.concat(tabelas, ignore_index=True)
    else:
        raise ValueError("formato não suportado")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def mapa_efetivo(arq: str) -> dict:
    """Relacionamento salvo pelo usuário ou, na falta dele, sugestão automática pelo nome da coluna."""
    cols = list(st.session_state.arquivos[arq].columns)
    sugerido = {c: next((x for x in cols if x.lower().strip() in (c, r.lower())), NAO_MAPEADO)
                for c, r in CAMPOS.items()}
    return {**sugerido, **st.session_state.mapas.get(arq, {})}


def padronizar(df_origem: pd.DataFrame, mapa: dict) -> pd.DataFrame:
    out = pd.DataFrame(index=df_origem.index)
    for campo in CAMPOS:
        col = mapa.get(campo, NAO_MAPEADO)
        out[campo] = df_origem[col] if col in df_origem.columns else np.nan

    for c in ["data_solicitacao", "data_agendamento", "data_consulta"]:
        out[c] = pd.to_datetime(out[c], errors="coerce", dayfirst=True)
    out["status"] = out["status"].astype(str).str.lower().map(
        lambda s: next((v for k, v in STATUS_PADRAO.items() if k in s), "Outro"))
    out["duracao_min"] = pd.to_numeric(out["duracao_min"], errors="coerce")

    out = out.dropna(subset=["data_consulta"]).copy()
    out["dias_espera"] = (out["data_consulta"] - out["data_agendamento"]).dt.days
    out["dias_agendamento"] = (out["data_agendamento"] - out["data_solicitacao"]).dt.days
    out["mes"] = out["data_consulta"].dt.to_period("M").dt.to_timestamp()
    return out.reset_index(drop=True)


# ----------------------------------------------------------------- estado inicial
def inicializar():
    if "arquivos" not in st.session_state:
        base = gerar_base_ficticia()
        st.session_state.arquivos = {"base_ficticia.csv": base}
        st.session_state.mapas = {}
        st.session_state.arquivo_ativo = "base_ficticia.csv"
        st.session_state.fonte = "base_ficticia.csv"
        st.session_state.base = padronizar(base, mapa_efetivo("base_ficticia.csv"))


inicializar()


# ----------------------------------------------------------------- utilitários de exibição
def fmt_int(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def pct(x) -> str:
    return "—" if pd.isna(x) else f"{x * 100:.1f}%".replace(".", ",")


def kpi(coluna, rotulo: str, valor: str, sub: str = ""):
    coluna.markdown(
        f'<div class="card"><div class="kpi-label">{rotulo}</div>'
        f'<div class="kpi-valor">{valor}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True)


def estilo(fig, altura: int = 330):
    fig.update_layout(template="plotly_white", height=altura, margin=dict(l=10, r=10, t=50, b=10),
                      paper_bgcolor="white", plot_bgcolor="white", font_color=TEXTO,
                      title_font_color=AZUL_ESC, legend_title_text="")
    return fig


def caixa(coluna):
    return coluna.container(border=True)


def resumo(df: pd.DataFrame, chaves: list) -> pd.DataFrame:
    t = df.groupby(chaves).agg(
        agendados=("status", "size"),
        comparecimentos=("status", lambda s: (s == "Compareceu").sum()),
        faltas=("status", lambda s: (s == "Faltou").sum()),
        cancelamentos=("status", lambda s: (s == "Cancelado").sum()),
        agendamento_medio_dias=("dias_agendamento", "mean"),
        espera_media_dias=("dias_espera", "mean"),
        duracao_media_min=("duracao_min", "mean"),
    ).reset_index()
    t["comparecimento_%"] = t.comparecimentos / t.agendados * 100
    # absenteísmo = faltas / (agendados - cancelados)
    t["absenteismo_%"] = t.faltas / (t.agendados - t.cancelamentos).clip(lower=1) * 100
    return t.round(1)


# ----------------------------------------------------------------- abas
def aba_inicio():
    base_ficticia = st.session_state.arquivos["base_ficticia.csv"]
    st.subheader("Bem-vindo ao painel do Instituto Ubuntu")
    st.write(
        "A base fictícia de atendimentos já está carregada e alimenta o dashboard. "
        "Para usar dados reais, envie seus arquivos na aba **Carga**, relacione as colunas em "
        "**Relacionamento**, padronize em **Padronizador** e acompanhe os indicadores em **Dashboard**."
    )
    c = st.columns(3)
    kpi(c[0], "Registros na base fictícia", fmt_int(len(base_ficticia)), "15 meses de atendimentos")
    kpi(c[1], "Médicos", str(base_ficticia["medico"].nunique()),
        f"{base_ficticia['especialidade'].nunique()} especialidades")
    kpi(c[2], "Base ativa no painel", st.session_state.fonte,
        f"{fmt_int(len(st.session_state.base))} registros padronizados")
    st.download_button("Baixar base fictícia (CSV)",
                       base_ficticia.to_csv(index=False).encode("utf-8-sig"),
                       "base_ficticia_instituto_ubuntu.csv", "text/csv")


def aba_carga():
    st.subheader("Carga de arquivos")
    st.caption("Envie CSV, Excel ou PDF com tabelas de atendimento.")
    enviados = st.file_uploader("Arquivos", type=["csv", "xlsx", "xls", "pdf"], accept_multiple_files=True)
    for arq in enviados or []:
        if arq.name not in st.session_state.arquivos:
            try:
                st.session_state.arquivos[arq.name] = ler_arquivo(arq)
                st.success(f"{arq.name} carregado.")
            except Exception as e:  # noqa: BLE001
                st.error(f"Não foi possível ler {arq.name}: {e}")
    st.selectbox("Arquivo ativo", list(st.session_state.arquivos), key="arquivo_ativo")
    df = st.session_state.arquivos[st.session_state.arquivo_ativo]
    st.caption(f"{len(df):,} linhas × {df.shape[1]} colunas".replace(",", "."))
    st.dataframe(df.head(200), use_container_width=True)


def aba_relacionamento():
    st.subheader("Relacionamento de colunas")
    st.caption("Para cada campo do painel, escolha a coluna correspondente no arquivo ativo.")
    arq = st.session_state.arquivo_ativo
    cols = list(st.session_state.arquivos[arq].columns)
    opcoes = [NAO_MAPEADO] + cols
    atual_map = mapa_efetivo(arq)
    novo = {}
    for campo, rotulo in CAMPOS.items():
        atual = atual_map.get(campo, NAO_MAPEADO)
        idx = opcoes.index(atual) if atual in opcoes else 0
        novo[campo] = st.selectbox(f"{rotulo}  ·  `{campo}`", opcoes, index=idx, key=f"map_{arq}_{campo}")
    if st.button("Salvar relacionamento", type="primary"):
        st.session_state.mapas[arq] = novo
        st.success("Relacionamento salvo. Siga para o Padronizador.")


def aba_padronizador():
    st.subheader("Padronizador")
    arq = st.session_state.arquivo_ativo
    mapa = mapa_efetivo(arq)
    pendentes = [CAMPOS[c] for c in CAMPOS if mapa.get(c, NAO_MAPEADO) == NAO_MAPEADO]
    if pendentes:
        st.warning("Campos sem coluna relacionada (ficarão vazios): " + ", ".join(pendentes))
    if st.button("Padronizar arquivo ativo", type="primary"):
        if mapa.get("data_consulta", NAO_MAPEADO) == NAO_MAPEADO:
            st.error("É obrigatório relacionar a data da consulta.")
        else:
            st.session_state.base = padronizar(st.session_state.arquivos[arq], mapa)
            st.session_state.fonte = arq
            st.success(f"{len(st.session_state.base):,} registros padronizados a partir de {arq}.".replace(",", "."))
    base = st.session_state.base
    st.caption(f"Base ativa no painel: {st.session_state.fonte} · {fmt_int(len(base))} registros")
    st.dataframe(base.head(200), use_container_width=True)
    c1, c2 = st.columns(2)
    c1.download_button("Baixar CSV", base.to_csv(index=False).encode("utf-8-sig"),
                       "base_padronizada.csv", "text/csv")
    buf = io.BytesIO()
    base.to_excel(buf, index=False)
    c2.download_button("Baixar Excel", buf.getvalue(), "base_padronizada.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def dashboard(base: pd.DataFrame):
    st.subheader("Painel de atendimento")
    if base.empty:
        st.warning("A base padronizada está vazia.")
        return

    with st.sidebar:
        st.markdown("### Filtros")
        dmin, dmax = base["data_consulta"].min().date(), base["data_consulta"].max().date()
        periodo = st.date_input("Período (data da consulta)", (dmin, dmax), min_value=dmin, max_value=dmax)
        esp = st.multiselect("Especialidade", sorted(base["especialidade"].dropna().unique()))
        med = st.multiselect("Médico", sorted(base["medico"].dropna().unique()))
        canal = st.multiselect("Canal de agendamento", sorted(base["canal_agendamento"].dropna().unique()))

    ini, fim = periodo if isinstance(periodo, (tuple, list)) and len(periodo) == 2 else (dmin, dmax)
    f = base[base["data_consulta"].dt.date.between(ini, fim)]
    if esp:
        f = f[f["especialidade"].isin(esp)]
    if med:
        f = f[f["medico"].isin(med)]
    if canal:
        f = f[f["canal_agendamento"].isin(canal)]
    if f.empty:
        st.info("Nenhum registro para os filtros selecionados.")
        return

    # ---- indicadores de produção
    total = len(f)
    cancel = int((f["status"] == "Cancelado").sum())
    comp = int((f["status"] == "Compareceu").sum())
    faltas = int((f["status"] == "Faltou").sum())
    validos = max(total - cancel, 1)
    dias_uteis = len(pd.bdate_range(ini, fim)) or 1
    capacidade = max(f["medico"].nunique() * dias_uteis * CAP_DIARIA, 1)

    k = st.columns(4)
    kpi(k[0], "Atendimentos agendados", fmt_int(total), f"{fmt_int(cancel)} cancelados")
    kpi(k[1], "Comparecimento", pct(comp / total), f"{fmt_int(comp)} consultas realizadas")
    kpi(k[2], "Absenteísmo", pct(faltas / validos), "faltas ÷ (agendados − cancelados)")
    kpi(k[3], "Taxa de ocupação", pct(validos / capacidade),
        f"{dias_uteis} dias úteis · {CAP_DIARIA} horários/médico/dia")

    k = st.columns(4)
    kpi(k[0], "Tempo médio de agendamento", f"{f['dias_agendamento'].mean():.1f} dias".replace(".", ","),
        "solicitação → agendamento")
    kpi(k[1], "Tempo médio de espera", f"{f['dias_espera'].mean():.1f} dias".replace(".", ","),
        "agendamento → consulta")
    kpi(k[2], "Duração média da consulta", f"{f['duracao_min'].mean():.0f} min",
        "consultas realizadas")
    kpi(k[3], "Cancelamentos", pct(cancel / total), f"{fmt_int(cancel)} registros")

    # ---- gráficos
    c1, c2 = st.columns([2, 1])
    mensal = f.groupby("mes").agg(
        agendados=("id_atendimento", "count"),
        comparecimentos=("status", lambda s: (s == "Compareceu").sum())).reset_index()
    with caixa(c1):
        fig = px.bar(mensal, x="mes", y=["agendados", "comparecimentos"], barmode="group",
                     color_discrete_sequence=[AZUL_CLARO, AZUL_ESC], title="Produção mensal")
        st.plotly_chart(estilo(fig), use_container_width=True)
    with caixa(c2):
        sc = f["status"].value_counts()
        fig = px.pie(names=sc.index, values=sc.values, hole=.55,
                     title="Distribuição por status", color_discrete_sequence=PALETA)
        st.plotly_chart(estilo(fig), use_container_width=True)

    c3, c4 = st.columns(2)
    cn = f["canal_agendamento"].value_counts(ascending=True)
    with caixa(c3):
        fig = px.bar(x=cn.values, y=cn.index, orientation="h",
                     title="Canal de agendamento", color_discrete_sequence=[AZUL])
        st.plotly_chart(estilo(fig), use_container_width=True)
    esp_t = resumo(f, ["especialidade"]).sort_values("absenteismo_%")
    with caixa(c4):
        fig = px.bar(esp_t, x="absenteismo_%", y="especialidade", orientation="h",
                     title="Absenteísmo por especialidade (%)", color_discrete_sequence=[AZUL_MED])
        st.plotly_chart(estilo(fig), use_container_width=True)

    c5, c6 = st.columns(2)
    with caixa(c5):
        fig = px.histogram(f, x="dias_espera", nbins=30,
                           title="Tempo de espera até a consulta (dias)", color_discrete_sequence=[AZUL])
        st.plotly_chart(estilo(fig), use_container_width=True)
    with caixa(c6):
        comp_mes = f.groupby("mes")["status"].apply(lambda s: (s == "Compareceu").mean() * 100).reset_index(name="%")
        fig = px.line(comp_mes, x="mes", y="%", markers=True,
                      title="Comparecimento mensal (%)", color_discrete_sequence=[AZUL])
        st.plotly_chart(estilo(fig), use_container_width=True)

    # ---- ranking
    st.markdown("#### Desempenho por médico")
    rk = resumo(f, ["medico", "especialidade"]).sort_values("agendados", ascending=False)
    st.dataframe(rk, use_container_width=True, hide_index=True)


# ----------------------------------------------------------------- layout principal
st.markdown(
    '<div class="cabecalho"><h2>Instituto Ubuntu</h2>'
    '<div>Painel de atendimento · agendamentos, consultas e produção</div></div>',
    unsafe_allow_html=True)

t_ini, t_dash, t_carga, t_pad, t_rel = st.tabs(
    ["🏠 Início", "📊 Dashboard", "📥 Carga", "🧩 Padronizador", "🔗 Relacionamento"])
with t_ini:
    aba_inicio()
with t_dash:
    render_dashboard(st.session_state.base)
with t_carga:
    aba_carga()
with t_pad:
    aba_padronizador()
with t_rel:
    aba_relacionamento()
