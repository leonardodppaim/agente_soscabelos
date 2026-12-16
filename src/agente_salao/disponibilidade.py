"""Cálculo de horários livres (regra central: nunca dois clientes no mesmo horário)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from .dominio import ConfiguracaoSalao, Servico

Intervalo = tuple[datetime, datetime]


def conflita(inicio: datetime, fim: datetime, ocupados: list[Intervalo]) -> bool:
    return any(inicio < o_fim and o_ini < fim for o_ini, o_fim in ocupados)


def horarios_livres(
    config: ConfiguracaoSalao,
    servico: Servico,
    ocupados: list[Intervalo],
    dia: date,
    agora: datetime,
) -> list[datetime]:
    tz = config.tz
    duracao = timedelta(minutes=servico.duracao_min)
    passo = timedelta(minutes=config.intervalo_minutos)
    minimo = agora + timedelta(minutes=config.antecedencia_minima_min)
    maximo = agora + timedelta(days=config.horizonte_dias)
    livres: list[datetime] = []
    for faixa in config.faixas(dia):
        t = datetime.combine(dia, faixa.inicio, tz)
        fim_faixa = datetime.combine(dia, faixa.fim, tz)
        while t + duracao <= fim_faixa:
            if minimo <= t <= maximo and not conflita(t, t + duracao, ocupados):
                livres.append(t)
            t += passo
    return livres


def janela_do_dia(config: ConfiguracaoSalao, dia: date) -> Intervalo:
    inicio = datetime.combine(dia, datetime.min.time(), config.tz)
    return inicio, inicio + timedelta(days=1)
