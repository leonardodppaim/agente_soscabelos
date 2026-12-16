"""Cálculo de horários livres.

Regra central (constituição): nunca marcar mais clientes no mesmo horário do que o serviço
permite. Cada atendimento já marcado tem um limite: o `max_simultaneos` do seu serviço, ou 1
para eventos criados manualmente (bloqueios, balcão), que são sempre exclusivos.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .dominio import Agendamento, ConfiguracaoSalao, Servico


@dataclass(frozen=True)
class Ocupacao:
    inicio: datetime
    fim: datetime
    limite: int = 1
    id_evento: str = ""


def ocupacoes_de(config: ConfiguracaoSalao, eventos: Iterable[Agendamento]) -> list[Ocupacao]:
    resultado = []
    for e in eventos:
        servico = config.servico(e.servico_id) if e.criado_pelo_agente else None
        limite = servico.max_simultaneos if servico else 1
        resultado.append(Ocupacao(e.inicio, e.fim, limite, e.id_evento))
    return resultado


def cabe(inicio: datetime, fim: datetime, limite: int, ocupacoes: list[Ocupacao]) -> bool:
    """True se um novo atendimento com esse limite cabe em [inicio, fim)."""
    sobrepostas = [o for o in ocupacoes if o.inicio < fim and inicio < o.fim]
    if not sobrepostas:
        return True
    marcos = sorted(
        {
            inicio,
            *(o.inicio for o in sobrepostas if o.inicio > inicio),
            *(o.fim for o in sobrepostas if o.fim < fim),
        }
    )
    for t in marcos:
        ativas = [o for o in sobrepostas if o.inicio <= t < o.fim]
        if ativas and len(ativas) + 1 > min(limite, *(o.limite for o in ativas)):
            return False
    return True


def horarios_livres(
    config: ConfiguracaoSalao,
    servico: Servico,
    ocupacoes: list[Ocupacao],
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
            if minimo <= t <= maximo and cabe(t, t + duracao, servico.max_simultaneos, ocupacoes):
                livres.append(t)
            t += passo
    return livres


def janela_do_dia(config: ConfiguracaoSalao, dia: date) -> tuple[datetime, datetime]:
    inicio = datetime.combine(dia, datetime.min.time(), config.tz)
    return inicio, inicio + timedelta(days=1)
