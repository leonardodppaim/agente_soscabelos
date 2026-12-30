from __future__ import annotations

import itertools
from dataclasses import replace
from datetime import datetime
from typing import Any

from ..dominio import Agendamento, NovoAgendamento
from . import Intervalo


class CalendarioFake:
    """Agenda em memória, com o mesmo comportamento esperado do Google Calendar."""

    def __init__(self) -> None:
        self.eventos: dict[str, Agendamento] = {}
        self._ids = itertools.count(1)

    def adicionar_evento_manual(self, inicio: datetime, fim: datetime, titulo: str = "Bloqueio"):
        ag = Agendamento(id_evento=f"m{next(self._ids)}", inicio=inicio, fim=fim, titulo=titulo)
        self.eventos[ag.id_evento] = ag
        return ag

    def ocupados(self, inicio: datetime, fim: datetime) -> list[Intervalo]:
        return [
            (e.inicio, e.fim) for e in self.eventos.values() if e.inicio < fim and inicio < e.fim
        ]

    def criar(self, novo: NovoAgendamento) -> Agendamento:
        ag = Agendamento(
            id_evento=f"e{next(self._ids)}",
            inicio=novo.inicio,
            fim=novo.fim,
            titulo=f"{novo.servico.nome} — {novo.nome_cliente}",
            telefone=novo.telefone,
            nome_cliente=novo.nome_cliente,
            servico_id=novo.servico.id,
            criado_pelo_agente=True,
        )
        self.eventos[ag.id_evento] = ag
        return ag

    def mover(self, id_evento: str, inicio: datetime, fim: datetime) -> Agendamento:
        ag = replace(self.eventos[id_evento], inicio=inicio, fim=fim, lembrete_enviado=False)
        self.eventos[id_evento] = ag
        return ag

    def cancelar(self, id_evento: str) -> None:
        self.eventos.pop(id_evento, None)

    def atualizar(self, id_evento: str, propriedades: dict[str, Any]) -> None:
        self.eventos[id_evento] = replace(self.eventos[id_evento], **propriedades)

    def anonimizar(self, id_evento: str, titulo: str) -> None:
        self.atualizar(id_evento, {"titulo": titulo, "telefone": "", "nome_cliente": ""})

    def obter(self, id_evento: str) -> Agendamento | None:
        return self.eventos.get(id_evento)

    def agendamentos_do_cliente(self, telefone: str, a_partir: datetime) -> list[Agendamento]:
        return sorted(
            (
                e
                for e in self.eventos.values()
                if e.criado_pelo_agente and e.telefone == telefone and e.inicio >= a_partir
            ),
            key=lambda e: e.inicio,
        )

    def agendamentos_entre(self, inicio: datetime, fim: datetime) -> list[Agendamento]:
        return sorted(
            (e for e in self.eventos.values() if inicio <= e.inicio < fim), key=lambda e: e.inicio
        )

    def sobrepostos(self, inicio: datetime, fim: datetime) -> list[Agendamento]:
        return sorted(
            (e for e in self.eventos.values() if e.inicio < fim and inicio < e.fim),
            key=lambda e: e.inicio,
        )
