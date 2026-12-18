from __future__ import annotations

from . import Transcricao


class TranscritorFake:
    """Para testes: devolve a transcrição cadastrada para cada áudio (ou None)."""

    def __init__(self) -> None:
        self.respostas: dict[bytes, Transcricao | None] = {}
        self.recebidos: list[bytes] = []

    def transcrever(self, audio: bytes) -> Transcricao | None:
        self.recebidos.append(audio)
        return self.respostas.get(audio)
