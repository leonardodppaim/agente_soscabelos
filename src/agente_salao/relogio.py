from datetime import datetime
from typing import Protocol
from zoneinfo import ZoneInfo


class Relogio(Protocol):
    def agora(self) -> datetime: ...


class RelogioSistema:
    def __init__(self, fuso: str = "America/Sao_Paulo") -> None:
        self.fuso = ZoneInfo(fuso)

    def agora(self) -> datetime:
        return datetime.now(self.fuso)


class RelogioFixo:
    """Relógio controlável para testes."""

    def __init__(self, momento: datetime) -> None:
        self.momento = momento

    def agora(self) -> datetime:
        return self.momento
