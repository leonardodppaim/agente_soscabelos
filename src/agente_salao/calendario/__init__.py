"""Módulo 002 — Integração com o Google Calendar (fonte da verdade da agenda)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

from ..dominio import Agendamento, NovoAgendamento

if TYPE_CHECKING:
    from ..configuracoes import Configuracoes

Intervalo = tuple[datetime, datetime]


class HorarioOcupado(Exception):
    """O horário deixou de estar livre entre a oferta e a confirmação."""


class Calendario(Protocol):
    def ocupados(self, inicio: datetime, fim: datetime) -> list[Intervalo]: ...
    def criar(self, novo: NovoAgendamento) -> Agendamento: ...
    def mover(self, id_evento: str, inicio: datetime, fim: datetime) -> Agendamento: ...
    def cancelar(self, id_evento: str) -> None: ...
    def atualizar(self, id_evento: str, propriedades: dict[str, Any]) -> None: ...
    def anonimizar(self, id_evento: str, titulo: str) -> None:
        """Tira nome e telefone do evento, sem mexer no horário (spec 014)."""
        ...

    def obter(self, id_evento: str) -> Agendamento | None: ...
    def agendamentos_do_cliente(self, telefone: str, a_partir: datetime) -> list[Agendamento]: ...
    def agendamentos_entre(self, inicio: datetime, fim: datetime) -> list[Agendamento]: ...
    def sobrepostos(self, inicio: datetime, fim: datetime) -> list[Agendamento]:
        """Todos os eventos que tocam [inicio, fim), inclusive os criados à mão."""
        ...


def criar_calendario(cfg: Configuracoes) -> Calendario:
    if cfg.calendario == "google":
        from .google import GoogleCalendario

        return GoogleCalendario(cfg.google_calendar_id)
    from .fake import CalendarioFake

    return CalendarioFake()
