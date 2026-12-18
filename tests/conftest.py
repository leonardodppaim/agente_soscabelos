from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from agente_salao.agente.agente import Agente
from agente_salao.agente.interpretador import InterpretadorRegras
from agente_salao.armazenamento.memoria import RepositorioMemoria
from agente_salao.calendario.fake import CalendarioFake
from agente_salao.configuracao import ler_configuracao
from agente_salao.dominio import MensagemRecebida
from agente_salao.relogio import RelogioFixo
from agente_salao.transcricao.fake import TranscritorFake
from agente_salao.whatsapp.fake import CanalFake

TZ = ZoneInfo("America/Sao_Paulo")
EXEMPLO = Path(__file__).parent.parent / "config" / "salao.exemplo.yaml"
DONO = "5511900000000"
CLIENTE = "5511988887777"


def dt(dia: int, hora: int, minuto: int = 0) -> datetime:
    """Datas de janeiro de 2027. Dia 12 é uma terça-feira."""
    return datetime(2027, 1, dia, hora, minuto, tzinfo=TZ)


class Ambiente:
    def __init__(self) -> None:
        self.config = ler_configuracao(EXEMPLO, telefone_dono=DONO)
        self.cal = CalendarioFake()
        self.canal = CanalFake()
        self.repo = RepositorioMemoria()
        self.relogio = RelogioFixo(dt(12, 10))  # terça, 10h
        self.transcritor = TranscritorFake()
        self.agente = Agente(
            self.config,
            self.cal,
            self.canal,
            self.repo,
            InterpretadorRegras(),
            self.relogio,
            self.transcritor,
        )
        self._n = 0

    def enviar(
        self,
        texto: str,
        contato: str = CLIENTE,
        nome: str = "Maria Souza",
        tipo: str = "text",
        nova: bool = False,
        midia_id: str = "",
    ) -> str:
        """nova=False simula cliente que já informou o nome antes (spec 010)."""
        if not nova and contato != DONO and nome and not self.repo.obter_nome_cliente(contato):
            self.repo.salvar_nome_cliente(contato, nome)
        self._n += 1
        self.agente.processar(
            MensagemRecebida(
                id=f"m{self._n}",
                contato=contato,
                texto=texto,
                tipo=tipo,
                nome_perfil=nome,
                midia_id=midia_id,
            )
        )
        return self.canal.ultimo_para(contato)

    def audio(
        self, transcricao: str | None, confianca: float | None = 0.9, contato: str = CLIENTE
    ) -> str:
        """Simula um áudio da cliente com a transcrição dada (None = falha na transcrição)."""
        from agente_salao.transcricao import Transcricao

        conteudo = f"audio-{self._n}".encode()
        self.canal.midias[f"midia{self._n}"] = conteudo
        self.transcritor.respostas[conteudo] = (
            None if transcricao is None else Transcricao(transcricao, confianca)
        )
        return self.enviar("", contato=contato, tipo="audio", midia_id=f"midia{self._n}")

    def conversa(self, contato: str = CLIENTE):
        return self.repo.obter_conversa(contato)


@pytest.fixture
def amb() -> Ambiente:
    return Ambiente()
