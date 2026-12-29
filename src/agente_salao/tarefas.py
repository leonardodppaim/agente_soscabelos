"""Tarefas com hora marcada no Google Cloud Tasks (spec 012).

No Cloud Run, o serviço quase para de processar depois que responde ao webhook. Por isso a
espera não pode ser feita em segundo plano: o Cloud Tasks chama o serviço na hora certa e
tenta de novo se falhar.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from .configuracoes import Configuracoes

MAX_TENTATIVAS = 5  # igual ao --max-attempts da fila em scripts/implantar.sh


class Agendador(Protocol):
    def agendar(self, acao: str, id_lote: str, quando: datetime) -> None: ...


class AgendadorCloudTasks:
    def __init__(
        self, projeto: str, regiao: str, fila: str, url: str, token: str, servico: Any | None = None
    ) -> None:
        if not (projeto and url and token):
            raise ValueError("FIRESTORE_PROJETO, URL_SERVICO e TAREFA_TOKEN são obrigatórios")
        if servico is None:
            import google.auth
            from googleapiclient.discovery import build

            credenciais, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            servico = build("cloudtasks", "v2", credentials=credenciais, cache_discovery=False)
        self.api = servico
        self.fila = f"projects/{projeto}/locations/{regiao}/queues/{fila}"
        self.url, self.token = url.rstrip("/"), token

    def agendar(self, acao: str, id_lote: str, quando: datetime) -> None:
        # Só o id do lote sai daqui: telefone e texto ficam no Firestore.
        tarefa = {
            "scheduleTime": quando.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "dispatchDeadline": "180s",
            "httpRequest": {
                "url": f"{self.url}/tarefas/{acao}/{id_lote}",
                "httpMethod": "POST",
                "headers": {"X-Tarefa-Token": self.token},
            },
        }
        fila = self.api.projects().locations().queues()
        fila.tasks().create(parent=self.fila, body={"task": tarefa}).execute()


def criar_agendador(cfg: Configuracoes) -> Agendador | None:
    if cfg.agendador == "desligado":
        return None
    return AgendadorCloudTasks(
        cfg.firestore_projeto or "",
        cfg.tarefas_regiao,
        cfg.tarefas_fila,
        cfg.url_servico,
        cfg.tarefa_token,
    )
