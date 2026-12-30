"""Mensagens que o salão manda por conta própria: a janela de 24 horas e a rotina de avisos."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING

from .agente.agente import JANELA_24H
from .configuracoes import Configuracoes
from .encomendas import enviar_resumo
from .pacotes import enviar_lembretes_de_parcela
from .retoque import enviar_convites

if TYPE_CHECKING:
    from .agente.agente import Agente

log = logging.getLogger(__name__)


def avisar_cliente(
    agente: Agente, telefone: str, texto: str, modelo: str, parametros: list[str]
) -> None:
    """Fora das 24 horas da última mensagem da cliente, a Meta só aceita modelos."""
    ultima = agente.repo.obter_ultima_mensagem(telefone)
    if ultima and agente.relogio.agora() - datetime.fromisoformat(ultima) < JANELA_24H:
        agente.canal.enviar_texto(telefone, texto)
    else:
        agente.canal.enviar_modelo(telefone, modelo, parametros)


def hora_de_avisar(agora: datetime) -> bool:
    """Das 9h às 18h, menos aos domingos (spec 015)."""
    return 9 <= agora.hour < 18 and agora.weekday() != 6


def rodar_avisos(agente: Agente, cfg: Configuracoes) -> dict[str, int]:
    """Chamada de hora em hora. Um aviso com problema não impede os outros."""
    tarefas: dict[str, Callable[[], int]] = {"resumo": lambda: enviar_resumo(agente)}
    if hora_de_avisar(agente.relogio.agora()):
        tarefas["convites"] = lambda: enviar_convites(agente, cfg.whatsapp_modelo_convite)
        tarefas["parcelas"] = lambda: enviar_lembretes_de_parcela(
            agente, cfg.whatsapp_modelo_parcela
        )
    feitos = {}
    for nome, tarefa in tarefas.items():
        try:
            feitos[nome] = tarefa()
        except Exception:  # noqa: BLE001 - tenta de novo na próxima hora
            log.exception("Falha na rotina de avisos: %s", nome)
            feitos[nome] = 0
    return feitos
