"""Transcrição de áudios recebidos pelo WhatsApp (spec 003).

O áudio vai só para o serviço de transcrição, nunca para o modelo de IA. Ele não é guardado e a
transcrição não vai para o log.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from ..configuracoes import Configuracoes


@dataclass
class Transcricao:
    texto: str
    confianca: float | None = None  # None quando o serviço não informa


class Transcritor(Protocol):
    def transcrever(self, audio: bytes) -> Transcricao | None:
        """Devolve None quando não consegue transcrever."""
        ...


class TranscritorDesligado:
    """Desenvolvimento local sem transcrição: todo áudio passa para o dono."""

    def transcrever(self, audio: bytes) -> Transcricao | None:
        return None


def criar_transcritor(cfg: Configuracoes) -> Transcritor:
    if cfg.transcritor == "google":
        from .google import TranscritorGoogle

        return TranscritorGoogle(cfg.firestore_projeto, cfg.transcricao_idioma)
    if cfg.transcritor == "fake":
        from .fake import TranscritorFake

        return TranscritorFake()
    return TranscritorDesligado()
