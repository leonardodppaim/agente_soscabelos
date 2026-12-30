"""Entrada no painel: link de uso único enviado ao dono e sessão guardada em cookie."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..agente.agente import Agente

VALIDADE_LINK = timedelta(minutes=10)
VALIDADE_SESSAO = timedelta(days=30)


def _resumo(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def _criar(agente: Agente, tipo: str, validade: timedelta) -> str:
    codigo = secrets.token_urlsafe(32)
    agente.repo.guardar_acesso(_resumo(codigo), tipo, agente.relogio.agora() + validade)
    return codigo


def link_do_painel(agente: Agente) -> str:
    if not agente.url_painel:
        return "O painel não está disponível aqui."
    codigo = _criar(agente, "link", VALIDADE_LINK)
    # Depois do "#", o código não vai para o servidor nem para os registros de acesso.
    return (
        f"Painel do salão: {agente.url_painel.rstrip('/')}/painel#entrar={codigo}\n"
        "O link vale 10 minutos e funciona uma vez. Não encaminhe para ninguém."
    )


def entrar(agente: Agente, codigo: str) -> str | None:
    """Troca o link por uma sessão. None se ele venceu ou já foi usado."""
    if not agente.repo.consumir_link(_resumo(codigo), agente.relogio.agora()):
        return None
    return _criar(agente, "sessao", VALIDADE_SESSAO)


def sessao_valida(agente: Agente, codigo: str | None) -> bool:
    return bool(codigo) and agente.repo.sessao_valida(_resumo(codigo), agente.relogio.agora())
