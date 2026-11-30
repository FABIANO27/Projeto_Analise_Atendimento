"""
Instituto Ubuntu · Painel de Atendimento
Execute com:  streamlit run app.py

Estrutura:
- app.py        carga, padronização, relacionamento e abas
- calculos.py   regras de média, dias úteis e dia específico
- dashboard.py  interface do painel (computador e celular)
"""
import io

import numpy as np
import pandas as pd
import streamlit as st

from dashboard import render_dashboard
from estilo import aplicar_tema, cabecalho

st.set_page_config(page_title="Instituto Ubuntu · Atendimento", page_icon="🏥", layout="wide")
aplicar_tema()

# ----------------------------------------------------------------- parâmetros
NAO_MAPEADO = "(não mapeado)"
HOJE = pd.Timestamp("2026-11-30")  # data de referência dos dados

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


def kpi(coluna, rotulo: str, valor: str, sub: str = ""):
    """Cartão de indicador com st.metric, sem HTML."""
    coluna.metric(rotulo, valor, sub or None, delta_color="off")


# ----------------------------------------------------------------- abas
def aba_inicio():
    base_ficticia = st.session_state.arquivos["base_ficticia.csv"]
    st.subheader("Bem-vindo ao painel do Instituto Ubuntu")
    st.write(
        "A base fictícia de atendimentos já está carregada e alimenta o dashboard. "
        "Para usar dados reais, envie seus arquivos na aba **Carga**, relacione as colunas em "
        "**Relacionamento**, padronize em **Padronizador** e acompanhe os indicadores em **Dashboard**."
    )
    c = st.columns(2)
    kpi(c[0], "Registros na base fictícia", fmt_int(len(base_ficticia)), "15 meses de atendimentos")
    kpi(c[1], "Médicos", str(base_ficticia["medico"].nunique()),
        f"{base_ficticia['especialidade'].nunique()} especialidades")
    c = st.columns(2)
    kpi(c[0], "Base ativa no painel", st.session_state.fonte,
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


# ----------------------------------------------------------------- layout principal
cabecalho("Painel de Atendimento", "agendamentos, consultas e produção")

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
