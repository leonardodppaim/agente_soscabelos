from __future__ import annotations

from datetime import datetime
from typing import Any

import google.auth
from googleapiclient.discovery import build

from ..dominio import Agendamento, NovoAgendamento
from . import Intervalo

ESCOPO = ["https://www.googleapis.com/auth/calendar"]
ORIGEM = "agente_salao"
DESCRICAO = "Agendado pelo agente do WhatsApp."


def _dt(valor: dict[str, str]) -> datetime:
    texto = valor.get("dateTime") or (valor["date"] + "T00:00:00+00:00")
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


class GoogleCalendario:
    """Usa as credenciais padrão do Google (no Cloud Run, a conta de serviço do próprio serviço).

    A agenda do salão precisa estar compartilhada com essa conta de serviço com a permissão
    "Fazer alterações nos eventos".
    """

    def __init__(self, calendar_id: str, servico: Any | None = None) -> None:
        if not calendar_id:
            raise ValueError("GOOGLE_CALENDAR_ID não configurado")
        self.calendar_id = calendar_id
        if servico is None:
            credenciais, _ = google.auth.default(scopes=ESCOPO)
            servico = build("calendar", "v3", credentials=credenciais, cache_discovery=False)
        self.api = servico

    def _para_agendamento(self, ev: dict[str, Any]) -> Agendamento:
        priv = ev.get("extendedProperties", {}).get("private", {})
        return Agendamento(
            id_evento=ev["id"],
            inicio=_dt(ev["start"]),
            fim=_dt(ev["end"]),
            titulo=ev.get("summary", ""),
            telefone=priv.get("telefone", ""),
            nome_cliente=priv.get("nome_cliente", ""),
            servico_id=priv.get("servico_id", ""),
            status=priv.get("status", "confirmado"),
            lembrete_enviado=priv.get("lembrete_enviado") == "sim",
            criado_pelo_agente=priv.get("origem") == ORIGEM,
        )

    def ocupados(self, inicio: datetime, fim: datetime) -> list[Intervalo]:
        corpo = {
            "timeMin": inicio.isoformat(),
            "timeMax": fim.isoformat(),
            "items": [{"id": self.calendar_id}],
        }
        resp = self.api.freebusy().query(body=corpo).execute()
        cal = resp["calendars"][self.calendar_id]
        if cal.get("errors"):
            raise RuntimeError(f"erro ao ler a agenda: {cal['errors']}")
        return [(_dt({"dateTime": b["start"]}), _dt({"dateTime": b["end"]})) for b in cal["busy"]]

    def criar(self, novo: NovoAgendamento) -> Agendamento:
        corpo = {
            "summary": f"{novo.servico.nome} — {novo.nome_cliente}",
            "description": DESCRICAO,
            "start": {"dateTime": novo.inicio.isoformat()},
            "end": {"dateTime": novo.fim.isoformat()},
            "extendedProperties": {
                "private": {
                    "origem": ORIGEM,
                    "telefone": novo.telefone,
                    "nome_cliente": novo.nome_cliente,
                    "servico_id": novo.servico.id,
                    "status": "confirmado",
                    "lembrete_enviado": "nao",
                }
            },
        }
        ev = self.api.events().insert(calendarId=self.calendar_id, body=corpo).execute()
        return self._para_agendamento(ev)

    def mover(self, id_evento: str, inicio: datetime, fim: datetime) -> Agendamento:
        corpo = {
            "start": {"dateTime": inicio.isoformat()},
            "end": {"dateTime": fim.isoformat()},
            "extendedProperties": {"private": {"lembrete_enviado": "nao"}},
        }
        ev = (
            self.api.events()
            .patch(calendarId=self.calendar_id, eventId=id_evento, body=corpo)
            .execute()
        )
        return self._para_agendamento(ev)

    def cancelar(self, id_evento: str) -> None:
        self.api.events().delete(calendarId=self.calendar_id, eventId=id_evento).execute()

    def atualizar(self, id_evento: str, propriedades: dict[str, Any]) -> None:
        priv = {}
        for k, v in propriedades.items():
            priv[k] = ("sim" if v else "nao") if isinstance(v, bool) else str(v)
        self.api.events().patch(
            calendarId=self.calendar_id,
            eventId=id_evento,
            body={"extendedProperties": {"private": priv}},
        ).execute()

    def anonimizar(self, id_evento: str, titulo: str) -> None:
        self.api.events().patch(
            calendarId=self.calendar_id,
            eventId=id_evento,
            body={
                "summary": titulo,
                "description": DESCRICAO,
                # No patch, null remove a propriedade.
                "extendedProperties": {"private": {"telefone": None, "nome_cliente": None}},
            },
        ).execute()

    def obter(self, id_evento: str) -> Agendamento | None:
        ev = self.api.events().get(calendarId=self.calendar_id, eventId=id_evento).execute()
        return None if ev.get("status") == "cancelled" else self._para_agendamento(ev)

    def _listar(self, **filtros: Any) -> list[Agendamento]:
        itens: list[dict[str, Any]] = []
        token = None
        while True:
            resp = (
                self.api.events()
                .list(
                    calendarId=self.calendar_id,
                    singleEvents=True,
                    orderBy="startTime",
                    pageToken=token,
                    **filtros,
                )
                .execute()
            )
            itens += resp.get("items", [])
            token = resp.get("nextPageToken")
            if not token:
                break
        return [self._para_agendamento(e) for e in itens if e.get("status") != "cancelled"]

    def agendamentos_do_cliente(self, telefone: str, a_partir: datetime) -> list[Agendamento]:
        return self._listar(
            timeMin=a_partir.isoformat(),
            privateExtendedProperty=[f"origem={ORIGEM}", f"telefone={telefone}"],
        )

    def agendamentos_entre(self, inicio: datetime, fim: datetime) -> list[Agendamento]:
        return [
            a
            for a in self._listar(timeMin=inicio.isoformat(), timeMax=fim.isoformat())
            if a.inicio >= inicio
        ]

    def sobrepostos(self, inicio: datetime, fim: datetime) -> list[Agendamento]:
        # timeMin/timeMax da API já devolvem os eventos que se sobrepõem à janela.
        return self._listar(timeMin=inicio.isoformat(), timeMax=fim.isoformat())
