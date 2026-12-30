"""Módulo 005 — Lembretes enviados antes do horário."""

from __future__ import annotations

import logging
from datetime import timedelta

from .agente.agente import Agente, fmt_hora
from .agente.textos import data_por_extenso
from .dominio import Conversa

log = logging.getLogger(__name__)
FOLGA = timedelta(hours=1)


def enviar_lembretes(agente: Agente, nome_modelo: str) -> int:
    agora = agente.relogio.agora()
    alvo = agora + timedelta(hours=agente.config.horas_lembrete)
    enviados = 0
    for ag in agente.cal.agendamentos_entre(alvo - FOLGA, alvo + FOLGA):
        if not ag.criado_pelo_agente or not ag.telefone or ag.lembrete_enviado:
            continue
        servico = agente.config.servico(ag.servico_id)
        parametros = [
            ag.nome_cliente or "cliente",
            servico.nome if servico else "seu horário",
            data_por_extenso(ag.inicio.date()),
            fmt_hora(ag.inicio),
        ]
        try:
            agente.canal.enviar_modelo(ag.telefone, nome_modelo, parametros)
        except Exception:  # noqa: BLE001
            log.exception("Falha ao enviar lembrete do evento %s", ag.id_evento)
            continue
        agente.cal.atualizar(ag.id_evento, {"lembrete_enviado": True})
        conversa = agente.repo.obter_conversa(ag.telefone) or Conversa(contato=ag.telefone)
        if conversa.estado != "com_humano":
            conversa.reiniciar()
            conversa.midias = []
            conversa.estado, conversa.acao, conversa.alvo_evento = (
                "confirmando",
                "lembrete",
                ag.id_evento,
            )
            conversa.servico_id = ag.servico_id
            agente._salvar(conversa)
        agente.repo.registrar_auditoria("lembrete_enviado", {"evento": ag.id_evento})
        enviados += 1
    return enviados
