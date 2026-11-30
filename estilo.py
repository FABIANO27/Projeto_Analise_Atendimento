"""
Estilo visual do painel: cores dos cartões, cabeçalho e bloco de filtros fixo.

Este é o único módulo do projeto com CSS. O Streamlit não oferece cores de
cartão nem posicionamento fixo em Python puro, então o CSS fica concentrado aqui.

Uso no app.py (logo após st.set_page_config):
    from estilo import aplicar_tema, cabecalho
    aplicar_tema()

Requer Streamlit com suporte a st.container(key=...), ou seja, uma versão recente.
"""
import streamlit as st

VERDE_ESC = "#0B4F3C"
VERDE_MED = "#2E8B63"
VERDE_CLARO = "#6FBF9A"
FUNDO = "#F4F6F5"
BORDA = "#DDE3E0"
TEXTO_SUAVE = "#6B7A76"

CSS = f"""
<style>
.stApp {{ background: {FUNDO}; }}
h1, h2, h3, h4 {{ color: {VERDE_ESC}; }}

/* cabeçalho em faixa verde */
.cabecalho {{
    background: linear-gradient(90deg, {VERDE_ESC}, {VERDE_MED});
    color: #FFFFFF; border-radius: 12px; padding: 14px 18px; margin-bottom: 10px;
}}
.cabecalho .rotulo {{ font-size: .75rem; letter-spacing: .08em; opacity: .85; text-transform: uppercase; }}
.cabecalho .titulo {{ font-size: 1.35rem; font-weight: 700; line-height: 1.2; }}
.cabecalho .sub {{ font-size: .85rem; opacity: .9; }}

/* indicadores como cartões brancos */
div[data-testid="stMetric"] {{
    background: #FFFFFF; border: 1px solid {BORDA}; border-radius: 14px;
    padding: 14px 18px; box-shadow: 0 1px 3px rgba(11,79,60,.08); margin-bottom: 10px;
}}
div[data-testid="stMetricLabel"] p {{
    font-size: .78rem; text-transform: uppercase; letter-spacing: .05em; color: {TEXTO_SUAVE};
}}
div[data-testid="stMetricValue"] {{ color: {VERDE_ESC}; font-weight: 700; }}

/* bloco de filtros e legenda fixo ao rolar a página */
.st-key-filtros_fixos {{
    position: sticky; top: 0; z-index: 999;
    background: {FUNDO}; padding: 8px 0 6px 0;
}}
</style>
"""


def aplicar_tema():
    st.markdown(CSS, unsafe_allow_html=True)


def cabecalho(titulo: str, subtitulo: str, rotulo: str = "Instituto Ubuntu"):
    st.markdown(
        f'<div class="cabecalho"><div class="rotulo">{rotulo}</div>'
        f'<div class="titulo">{titulo}</div><div class="sub">{subtitulo}</div></div>',
        unsafe_allow_html=True,
    )
