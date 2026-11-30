"""
Cálculos do painel em Python puro (pandas). Sem CSS, sem JavaScript.

"Realizadas" = status "Compareceu" (mesmo critério do card "Consultas realizadas").
"""
import pandas as pd

# Feriados nacionais de 2026 que caem em dias úteis.
# Corpus Christi (04/06) é ponto facultativo e Carnaval não é descontado.
# Ajuste conforme o funcionamento da clínica.
FERIADOS_2026 = pd.DatetimeIndex(pd.to_datetime([
    "2025-12-25",  # Natal (quinta), dentro do período da base
    "2026-01-01", "2026-04-03", "2026-04-21", "2026-05-01",
    "2026-09-07", "2026-10-12", "2026-11-02", "2026-11-20",
]))


def dias_uteis(inicio, fim, feriados: pd.DatetimeIndex = FERIADOS_2026) -> pd.DatetimeIndex:
    """Dias úteis (seg a sex, sem feriados) entre inicio e fim, inclusive."""
    return pd.bdate_range(inicio, fim).difference(feriados)


def realizadas(base: pd.DataFrame) -> pd.Series:
    """Datas (normalizadas, sem hora) das consultas realizadas."""
    sel = base.loc[base["status"] == "Compareceu", "data_consulta"]
    return pd.to_datetime(sel).dt.normalize()


def media_por_dia_util(datas_realizadas: pd.Series, inicio, fim) -> float:
    """Total de consultas realizadas ÷ número de dias úteis do período."""
    dias = dias_uteis(inicio, fim)
    if len(dias) == 0:
        return float("nan")
    return datas_realizadas.isin(dias).sum() / len(dias)


def atendimentos_no_dia(datas_realizadas: pd.Series, dia):
    """
    Total de consultas realizadas em um dia específico.
    Retorna None se o dia não for útil (fim de semana ou feriado).
    """
    dia = pd.Timestamp(dia).normalize()
    if len(dias_uteis(dia, dia)) == 0:
        return None  # sem expediente
    return int((datas_realizadas == dia).sum())


def media_por_dia_do_mes(datas_realizadas: pd.Series, inicio, fim) -> pd.Series:
    """
    Série de 1 a 31 para o gráfico. Cada valor é:
    total de consultas realizadas no dia N do mês ÷ número de dias úteis com número N.
    Dias úteis sem consulta entram como zero.
    """
    dias = dias_uteis(inicio, fim)
    por_dia = pd.Series(0, index=dias, dtype=float)
    dentro = datas_realizadas[datas_realizadas.isin(dias)]
    por_dia = por_dia.add(dentro.value_counts(), fill_value=0)
    return por_dia.groupby(por_dia.index.day).mean()
