"""Módulo 006 — Atendimento humano: comandos do dono enviados pelo WhatsApp."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import TYPE_CHECKING

from .agente.agente import AJUDA_DONO, fmt_hora
from .agente.interpretador import identificar_servico
from .agente.textos import data_por_extenso
from .dominio import Conversa, MensagemRecebida
from .exclusao import apagar_a_pedido
from .painel.acesso import link_do_painel

if TYPE_CHECKING:
    from .agente.agente import Agente


def _so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def devolver_ao_agente(agente: Agente, tel: str) -> None:
    conversa = agente._carregar_conversa(tel)
    conversa.reiniciar()
    conversa.midias = []
    agente._salvar(conversa)
    agente.repo.registrar_auditoria("devolveu_ao_agente", {"contato": tel})


def executar_comando_dono(agente: Agente, texto: str) -> None:
    dono = agente.config.telefone_dono
    responder = lambda t: agente.canal.enviar_texto(dono, t)  # noqa: E731
    cmd, _, resto = texto.strip().partition(" ")
    cmd = cmd.lower()
    resto = resto.strip()

    if cmd == "#ajuda":
        responder(AJUDA_DONO)
    elif cmd in ("#assumir", "#devolver"):
        tel = _so_digitos(resto)
        if not tel:
            responder(f"Use: {cmd} <telefone>")
            return
        conversa = agente._carregar_conversa(tel)
        if cmd == "#assumir":
            agente.passar_para_humano(conversa, "o dono assumiu a conversa")
        else:
            devolver_ao_agente(agente, tel)
            responder(f"Conversa com {tel} devolvida ao agente.")
    elif cmd == "#responder":
        alvo, sep, mensagem = resto.partition(":")
        tel = _so_digitos(alvo)
        if not tel or not sep or not mensagem.strip():
            responder("Use: #responder <telefone>: <texto>")
            return
        agente.canal.enviar_texto(tel, mensagem.strip())
        agente.repo.registrar_auditoria("dono_respondeu", {"contato": tel})
    elif cmd == "#agenda":
        agora = agente.relogio.agora()
        inicio = agora.replace(hour=0, minute=0, second=0, microsecond=0)
        eventos = agente.cal.agendamentos_entre(inicio, inicio + timedelta(days=2))
        if not eventos:
            responder("Nenhum horário hoje nem amanhã.")
            return
        linhas, dia_atual = [], None
        for e in eventos:
            if e.inicio.date() != dia_atual:
                dia_atual = e.inicio.date()
                linhas.append(f"\n{data_por_extenso(dia_atual)}:")
            linhas.append(f"{fmt_hora(e.inicio)}–{fmt_hora(e.fim)} {e.titulo}")
        responder("Agenda:" + "\n".join(linhas))
    elif cmd == "#marcar":
        cabecalho, sep, pedido = resto.partition(":")
        partes = cabecalho.split(maxsplit=1)
        tel = _so_digitos(partes[0]) if partes else ""
        nome = partes[1].strip() if len(partes) > 1 else ""
        if not tel or not nome or not sep:
            responder(
                "Use: #marcar <telefone> <nome>: <pedido>\n"
                "Exemplo: #marcar 5511999999999 Maria: corte sexta às 15h"
            )
            return
        conversa = agente.repo.obter_conversa(dono) or Conversa(contato=dono)
        conversa.reiniciar()
        conversa.procuracao_telefone, conversa.procuracao_nome = tel, nome
        agente._salvar(conversa)
        if not agente.repo.obter_nome_cliente(tel):
            agente.repo.salvar_nome_cliente(tel, nome)
        agente.processar(
            MensagemRecebida(id="", contato=dono, texto=pedido.strip() or "quero marcar")
        )
    elif cmd == "#painel":
        responder(link_do_painel(agente))
    elif cmd == "#apagar":
        responder(apagar_a_pedido(agente, resto))
    elif cmd == "#servicos":
        linhas = []
        for sv in agente.config.servicos:
            simult = (
                "um por vez"
                if sv.max_simultaneos == 1
                else f"até {sv.max_simultaneos} ao mesmo tempo"
            )
            linhas.append(f"- {sv.nome} ({sv.id}): {sv.duracao_min} min, {simult}")
        responder("Serviços:\n" + "\n".join(linhas))
    elif cmd == "#simultaneo":
        partes = resto.rsplit(maxsplit=1)
        servicos = agente.config.servicos
        sid = identificar_servico(partes[0], servicos) if len(partes) == 2 else None
        if not sid or not partes[1].isdigit() or not 1 <= int(partes[1]) <= 10:
            nomes = ", ".join(sv.id for sv in servicos)
            responder(f"Use: #simultaneo <serviço> <número de 1 a 10>\nServiços: {nomes}")
            return
        n = int(partes[1])
        novos = [
            sv.model_copy(update={"max_simultaneos": n}) if sv.id == sid else sv for sv in servicos
        ]
        agente.config = agente.config.model_copy(update={"servicos": novos})
        agente.repo.salvar_configuracao(agente.config)
        agente.repo.registrar_auditoria("alterou_simultaneo", {"servico": sid, "max": n})
        nome = agente.config.servico(sid).nome
        if n == 1:
            responder(f"Pronto: {nome} volta a ser um cliente por vez.")
        else:
            responder(f"Pronto: {nome} agora aceita até {n} clientes ao mesmo tempo.")
    else:
        responder("Comando não reconhecido.\n" + AJUDA_DONO)
