"""Módulo 009 — Simulador web: o agente real com clientes fictícias, sem WhatsApp.

Cada visitante ganha uma sessão com cinco clientes e um dono fictícios. A agenda e o
interpretador são os do serviço; o canal só guarda as respostas para a página mostrar.
"""

from __future__ import annotations

import hmac
import logging
import re
import secrets
import threading
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from importlib import resources
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .agente.agente import Agente
from .armazenamento.memoria import RepositorioMemoria
from .dominio import Agendamento, MensagemRecebida, NovoAgendamento
from .lembretes import FOLGA, enviar_lembretes
from .relogio import RelogioFixo

if TYPE_CHECKING:
    from .app import Dependencias

log = logging.getLogger(__name__)

MAX_SESSOES = 50
DIAS_LEMBRETE = 3
DIAS_AGENDA = 21
NOME_DONO = "Dono do salão"
# (nome, (serviço, a partir de quanto tempo, hora preferida)) — três já chegam com horário.
CLIENTES: list[tuple[str, tuple[str, timedelta, int] | None]] = [
    ("Maria Souza", None),
    ("Ana Lima", ("corte", timedelta(hours=24), 15)),
    ("Juliana Costa", ("coloracao", timedelta(days=2), 9)),
    ("Carla Mendes", ("escova", timedelta(days=3), 10)),
    ("Fernanda Rocha", None),
]


def eh_ficticio(telefone: str) -> bool:
    """10 dígitos começando com 999: nenhum telefone real tem esse formato."""
    return bool(re.fullmatch(r"999\d{7}", telefone))


class CanalCaptura:
    """Guarda as respostas do agente para a página; nada sai pelo WhatsApp."""

    def __init__(self) -> None:
        self.fila: list[dict[str, Any]] = []

    def enviar_texto(self, contato: str, texto: str) -> None:
        self.fila.append({"para": contato, "tipo": "texto", "texto": texto})

    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None:
        self.fila.append({"para": contato, "tipo": "modelo", "params": parametros})

    def enviar_aviso(self, contato: str, nome: str, parametros: list[str], texto: str) -> None:
        self.enviar_texto(contato, texto)

    def mostrar_digitando(self, id_mensagem: str) -> None:
        pass  # o simulador responde na hora (spec 012)

    def encaminhar_midia(self, contato: str, midia: dict[str, str]) -> None:
        self.enviar_texto(contato, midia["legenda"])

    def baixar_midia(self, midia_id: str) -> bytes:
        raise LookupError("o simulador só envia texto")

    def retirar(self) -> list[dict[str, Any]]:
        saidas, self.fila = self.fila, []
        return saidas


class _SoDaSessao:
    """Agenda que, na rotina de lembretes, só enxerga os eventos da sessão."""

    def __init__(self, cal: Any, telefones: set[str]) -> None:
        self._cal, self._tels = cal, telefones

    def agendamentos_entre(self, inicio, fim) -> list[Agendamento]:
        return [e for e in self._cal.agendamentos_entre(inicio, fim) if e.telefone in self._tels]

    def __getattr__(self, nome: str) -> Any:
        return getattr(self._cal, nome)


@dataclass
class Sessao:
    id: str
    agente: Agente
    canal: CanalCaptura
    clientes: dict[str, str]  # telefone -> nome
    dono: str

    @property
    def telefones(self) -> set[str]:
        return {*self.clientes, self.dono}


class Simulador:
    def __init__(self, base: Agente) -> None:
        self.base = base
        self.sessoes: OrderedDict[str, Sessao] = OrderedDict()
        self.trava = threading.Lock()

    # ---------------------------------------------------------------- sessões
    def criar(self) -> Sessao:
        with self.trava:
            sid = f"{secrets.randbelow(10**6):06d}"
            while sid in self.sessoes:
                sid = f"{secrets.randbelow(10**6):06d}"
            dono = f"999{sid}0"
            clientes = {f"999{sid}{i}": nome for i, (nome, _) in enumerate(CLIENTES, 1)}
            canal = CanalCaptura()
            config = self.base.config.model_copy(update={"telefone_dono": dono})
            agente = Agente(
                config,
                self.base.cal,
                canal,
                RepositorioMemoria(),
                self.base.interp,
                self.base.relogio,
            )
            sessao = Sessao(sid, agente, canal, clientes, dono)
            self.sessoes[sid] = sessao
            while len(self.sessoes) > MAX_SESSOES:
                self.sessoes.popitem(last=False)
            ativos = {t for s in self.sessoes.values() for t in s.telefones}
        self._remover_eventos(lambda t: t not in ativos)
        self._semear(sessao)
        return sessao

    def obter(self, sid: str) -> Sessao:
        with self.trava:
            sessao = self.sessoes[sid]
            self.sessoes.move_to_end(sid)
            return sessao

    def recomecar(self, sessao: Sessao) -> None:
        self._remover_eventos(lambda t: t in sessao.telefones)
        sessao.agente.repo = RepositorioMemoria()
        sessao.agente.config = self.base.config.model_copy(update={"telefone_dono": sessao.dono})
        sessao.canal.retirar()
        self._semear(sessao)

    # ---------------------------------------------------------------- agenda
    def _futuros_ficticios(self) -> list[Agendamento]:
        agora = self.base.relogio.agora()
        fim = agora + timedelta(days=self.base.config.horizonte_dias + 1)
        return [
            e
            for e in self.base.cal.agendamentos_entre(agora, fim)
            if e.criado_pelo_agente and eh_ficticio(e.telefone)
        ]

    def _remover_eventos(self, remover: Callable[[str], bool]) -> None:
        for e in self._futuros_ficticios():
            if remover(e.telefone):
                self.base.cal.cancelar(e.id_evento)

    def _semear(self, sessao: Sessao) -> None:
        agora = self.base.relogio.agora()
        for (tel, nome), (_, semente) in zip(sessao.clientes.items(), CLIENTES, strict=True):
            if not semente:
                continue
            servico_id, depois, hora = semente
            servico = sessao.agente.config.servico(servico_id)
            if not servico:
                continue
            inicio = self._vaga(sessao.agente, servico, agora + depois, hora)
            if inicio:
                fim = inicio + timedelta(minutes=servico.duracao_min)
                self.base.cal.criar(NovoAgendamento(inicio, fim, tel, nome, servico))
                sessao.agente.repo.salvar_nome_cliente(tel, nome)  # cliente que volta

    @staticmethod
    def _vaga(agente: Agente, servico, a_partir, hora: int):
        for k in range(21):
            dia = (a_partir + timedelta(days=k)).date()
            livres = [h for h in agente._livres_no_dia(servico, dia) if h >= a_partir]
            if livres:
                return min(livres, key=lambda h: abs(h.hour * 60 + h.minute - hora * 60))
        return None

    def agenda(self, sessao: Sessao) -> list[dict[str, Any]]:
        agora = self.base.relogio.agora()
        ini = agora.replace(hour=0, minute=0, second=0, microsecond=0)
        eventos = []
        for e in self.base.cal.agendamentos_entre(ini, ini + timedelta(days=DIAS_AGENDA)):
            item = {"inicio": e.inicio.isoformat(), "fim": e.fim.isoformat()}
            if e.telefone in sessao.clientes:
                servico = sessao.agente.config.servico(e.servico_id)
                item |= {
                    "tipo": "sessao",
                    "servico": servico.nome if servico else "",
                    "cliente": sessao.clientes[e.telefone],
                    "lembrete": e.lembrete_enviado,
                    "confirmado": e.status == "confirmado_cliente",
                }
            else:  # evento real ou de outra sessão: só "ocupado", sem nome (LGPD)
                item["tipo"] = "outro_teste" if eh_ficticio(e.telefone) else "agenda"
            eventos.append(item)
        return eventos

    def estados(self, sessao: Sessao) -> dict[str, str]:
        res = {}
        for t in sessao.telefones:
            c = sessao.agente.repo.obter_conversa(t)
            res[t] = c.estado if c else "livre"
        return res

    # ---------------------------------------------------------------- ações
    def mensagem(self, sessao: Sessao, contato: str, texto: str) -> dict[str, Any]:
        nome = NOME_DONO if contato == sessao.dono else sessao.clientes[contato]
        erro = None
        try:
            sessao.agente.processar(
                MensagemRecebida(
                    id=f"sim-{secrets.token_hex(6)}", contato=contato, texto=texto, nome_perfil=nome
                )
            )
        except Exception:  # noqa: BLE001 - a página mostra o aviso e segue
            log.exception("Erro no simulador (sessão %s)", sessao.id)
            erro = "O agente teve um erro ao responder. Tente de novo."
        return {"saidas": sessao.canal.retirar(), "erro": erro}

    def lembretes(self, sessao: Sessao, modelo: str) -> dict[str, Any]:
        """Dispara agora o lembrete que a rotina mandaria um dia antes de cada horário."""
        agora = self.base.relogio.agora()
        antes = timedelta(hours=sessao.agente.config.horas_lembrete)
        cal = _SoDaSessao(self.base.cal, set(sessao.clientes))
        pendentes = [
            e
            for e in cal.agendamentos_entre(agora, agora + timedelta(days=DIAS_LEMBRETE))
            if e.criado_pelo_agente and not e.lembrete_enviado and e.inicio - antes >= agora - FOLGA
        ]
        total = 0
        for e in pendentes:
            momento = Agente(
                sessao.agente.config,
                cal,
                sessao.canal,
                sessao.agente.repo,
                sessao.agente.interp,
                RelogioFixo(e.inicio - antes),
            )
            total += enviar_lembretes(momento, modelo)
        return {"saidas": sessao.canal.retirar(), "total": total}

    def resumo(self, sessao: Sessao) -> dict[str, Any]:
        return {
            "sessao": sessao.id,
            "salao": self.base.config.nome,
            "agora": self.base.relogio.agora().isoformat(),
            "dono": sessao.dono,
            "clientes": [{"tel": t, "nome": n} for t, n in sessao.clientes.items()],
        }


# -------------------------------------------------------------------- rotas
class PedidoSessao(BaseModel):
    sessao: str = Field(max_length=6)


class PedidoMensagem(PedidoSessao):
    contato: str = Field(max_length=20)
    texto: str = Field(min_length=1, max_length=500)


def registrar_simulador(app: FastAPI, deps: Callable[[], Dependencias]) -> None:
    estado: dict[str, Simulador] = {}

    def simulador() -> Simulador:
        d = deps()
        if not d.cfg.simulador_chave or d.cfg.ambiente == "producao":
            raise HTTPException(status_code=404)
        if "s" not in estado:
            estado["s"] = Simulador(d.agente)
        return estado["s"]

    def checar(chave: str | None) -> None:
        esperado = deps().cfg.simulador_chave
        if not chave or not hmac.compare_digest(chave, esperado):
            raise HTTPException(status_code=401, detail="chave inválida")

    def sessao(sim: Simulador, sid: str) -> Sessao:
        try:
            return sim.obter(sid)
        except KeyError as e:
            raise HTTPException(status_code=410, detail="sessão expirada") from e

    @app.get("/simulador", response_class=HTMLResponse, include_in_schema=False)
    def pagina(chave: str = Query("")) -> str:
        simulador()
        checar(chave)
        return resources.files("agente_salao").joinpath("estatico/simulador.html").read_text()

    @app.post("/simulador/api/sessao")
    def nova(x_simulador_chave: str | None = Header(default=None)) -> dict[str, Any]:
        sim = simulador()
        checar(x_simulador_chave)
        return sim.resumo(sim.criar())

    @app.post("/simulador/api/mensagem")
    def mensagem(
        pedido: PedidoMensagem, x_simulador_chave: str | None = Header(default=None)
    ) -> dict[str, Any]:
        sim = simulador()
        checar(x_simulador_chave)
        s = sessao(sim, pedido.sessao)
        if pedido.contato not in s.telefones:
            raise HTTPException(status_code=400, detail="contato fora da sessão")
        return sim.mensagem(s, pedido.contato, pedido.texto.strip())

    @app.post("/simulador/api/lembretes")
    def lembretes(
        pedido: PedidoSessao, x_simulador_chave: str | None = Header(default=None)
    ) -> dict[str, Any]:
        sim = simulador()
        checar(x_simulador_chave)
        return sim.lembretes(sessao(sim, pedido.sessao), deps().cfg.whatsapp_modelo_lembrete)

    @app.post("/simulador/api/recomecar")
    def recomecar(
        pedido: PedidoSessao, x_simulador_chave: str | None = Header(default=None)
    ) -> dict[str, Any]:
        sim = simulador()
        checar(x_simulador_chave)
        s = sessao(sim, pedido.sessao)
        sim.recomecar(s)
        return sim.resumo(s)

    @app.get("/simulador/api/agenda")
    def agenda(
        sessao_id: str = Query(alias="sessao"), x_simulador_chave: str | None = Header(default=None)
    ) -> dict[str, Any]:
        sim = simulador()
        checar(x_simulador_chave)
        s = sessao(sim, sessao_id)
        return {"eventos": sim.agenda(s), "estados": sim.estados(s)}
