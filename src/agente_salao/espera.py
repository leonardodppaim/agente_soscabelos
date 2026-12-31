"""Módulo 012 — Espera antes de responder, "digitando..." e envio com nova tentativa."""

from __future__ import annotations

import copy
import logging
import random
import secrets
import threading
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Any

from .agente.agente import CHAMAR_PESSOA, IGNORADOS, Agente
from .armazenamento import Repositorio
from .configuracoes import Configuracoes
from .dominio import Conversa, Lote, MensagemRecebida
from .tarefas import Agendador
from .whatsapp import CanalMensagens

log = logging.getLogger(__name__)
VALIDADE_MIDIA = timedelta(days=7)  # depois disso a Meta apaga o arquivo recebido


class FalhaNoEnvio(Exception):
    """Alguma resposta não saiu; o que falta está guardado no lote para a próxima tentativa."""


class CaixaDeSaida:
    """Guarda as respostas do agente para enviar depois, sem processar a mensagem de novo."""

    def __init__(self, canal: CanalMensagens) -> None:
        self.canal = canal
        self.saidas: list[dict[str, Any]] = []

    def enviar_texto(self, contato: str, texto: str) -> None:
        self.saidas.append({"tipo": "enviar_texto", "args": [contato, texto]})

    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None:
        self.saidas.append({"tipo": "enviar_modelo", "args": [contato, nome], "params": parametros})

    def enviar_aviso(self, contato: str, nome: str, parametros: list[str], texto: str) -> None:
        self.saidas.append(
            {"tipo": "enviar_aviso", "args": [contato, nome], "params": parametros, "texto": texto}
        )

    def mostrar_digitando(self, id_mensagem: str) -> None:
        self.canal.mostrar_digitando(id_mensagem)

    def encaminhar_midia(self, contato: str, midia: dict[str, str]) -> None:
        self.saidas.append({"tipo": "encaminhar_midia", "args": [contato], "midia": midia})

    def baixar_midia(self, midia_id: str) -> bytes:
        return self.canal.baixar_midia(midia_id)


def _enviar(canal: CanalMensagens, s: dict[str, Any]) -> None:
    if s["tipo"] == "enviar_texto":
        canal.enviar_texto(*s["args"])
    elif s["tipo"] == "enviar_modelo":
        canal.enviar_modelo(*s["args"], s["params"])
    elif s["tipo"] == "encaminhar_midia":
        canal.encaminhar_midia(*s["args"], s["midia"])
    else:
        canal.enviar_aviso(*s["args"], s["params"], s["texto"])


class Atendente:
    def __init__(
        self,
        agente: Agente,
        repo: Repositorio,
        cfg: Configuracoes,
        agendador: Agendador | None = None,
    ) -> None:
        self.agente, self.repo, self.cfg, self.agendador = agente, repo, cfg, agendador
        self.trava = threading.RLock()  # uma resposta por vez: volume de um salão

    # ------------------------------------------------------------------ chegada
    def receber(self, msg: MensagemRecebida) -> bool:
        """False se a mensagem é repetida e já foi tratada.

        Se falhar, pode ser chamado de novo com a mesma mensagem: completa só o que faltou.
        """
        agora = self.agente.relogio.agora()
        eh_dono = msg.contato == self.agente.config.telefone_dono
        if msg.tipo in IGNORADOS and not (eh_dono and self.repo.midias_pendentes()):
            if eh_dono:
                self.repo.registrar_ultima_mensagem(msg.contato, agora.isoformat())
            return True
        urgente = self.agente.urgente(msg)
        espera = 0 if urgente or not self.agendador else self._sortear(msg.contato)
        responder_em = agora + timedelta(seconds=espera)
        lote = Lote(
            id=secrets.token_hex(12),
            contato=msg.contato,
            responder_em=responder_em.isoformat(),
            mensagens=[asdict(msg)],
        )
        juntar = not urgente and self.agendador is not None
        recebido = self.repo.receber(msg.id, lote, agora, juntar)
        if not recebido:
            return False
        lote, agendar = recebido
        if agendar:
            self._agendar(lote, urgente)
        return True

    def _agendar(self, lote: Lote, urgente: bool) -> None:
        if not self.agendador:
            self.responder(lote.id, ultima=True)
            return
        responder_em = datetime.fromisoformat(lote.responder_em)
        try:
            self.agendador.agendar("responder", lote.id, responder_em)
        except Exception:  # noqa: BLE001 - melhor responder sem espera do que não responder
            log.exception("Falha ao agendar a resposta; respondendo na hora")
            # Se também falhar, o erro sobe, e o reenvio da Meta agenda este mesmo lote.
            self.responder(lote.id)
            return
        self.repo.marcar_agendado(lote.id)
        if urgente:
            return
        momento = responder_em - timedelta(seconds=self.cfg.digitando_segundos)
        if momento <= self.agente.relogio.agora():
            self.digitando(lote.id)
            return
        try:
            self.agendador.agendar("digitando", lote.id, momento)
        except Exception:  # noqa: BLE001 - a resposta já está agendada
            log.exception('Falha ao agendar o "digitando..."')

    def _sortear(self, contato: str) -> int:
        c = self.cfg
        if self.agente.primeira_mensagem(contato):
            return random.randint(c.espera_primeira_min, c.espera_primeira_max)
        return random.randint(c.espera_seguinte_min, c.espera_seguinte_max)

    # ------------------------------------------------------------------ digitando
    def digitando(self, id_lote: str) -> None:
        try:
            lote = self.repo.obter_lote(id_lote)
            if not lote or lote.estado != "aguardando":
                return
            if self.agente.vai_responder(lote.contato, [m["texto"] for m in lote.mensagens]):
                self.agente.canal.mostrar_digitando(lote.mensagens[-1]["id"])
        except Exception:  # noqa: BLE001 - é só um enfeite: nunca impede a resposta
            log.exception('Falha ao mostrar "digitando..."')

    # ------------------------------------------------------------------ resposta
    def responder(self, id_lote: str, ultima: bool = False) -> None:
        """Processa o lote e envia as respostas. Se falhar, pode ser chamado de novo."""
        with self.trava:
            inicio = self.repo.iniciar_lote(id_lote)
            if not inicio:
                return  # já respondido: o Cloud Tasks pode entregar a mesma tarefa duas vezes
            lote, retomada = inicio
            if lote.estado == "processando":
                self._processar(lote, retomada, ultima)
            self._enviar_saidas(lote, ultima)
            self.repo.concluir_lote(lote.id)

    def _processar(self, lote: Lote, retomada: bool, ultima: bool) -> None:
        if retomada and lote.conversa_antes:
            # A tentativa anterior parou no meio: recomeça de onde a conversa estava.
            self.repo.salvar_conversa(Conversa.de_dict(lote.conversa_antes))
        else:
            conversa = self.repo.obter_conversa(lote.contato) or Conversa(contato=lote.contato)
            lote.conversa_antes = conversa.para_dict()
            self.repo.salvar_lote(lote)
        caixa = CaixaDeSaida(self.agente.canal)
        agente = copy.copy(self.agente)
        agente.canal = caixa
        try:
            agente.processar_lote([MensagemRecebida(**m) for m in lote.mensagens], retomada)
        except Exception:
            if not ultima:
                raise
            log.exception("Erro ao processar o lote %s; chamando uma pessoa", lote.id)
            caixa.saidas = []
            self._chamar_pessoa(agente, lote)
        pendentes = []
        if lote.contato == agente.config.telefone_dono:
            pendentes = self.repo.midias_pendentes()
            self._entregar_pendentes(agente, pendentes)
        self.agente.config = agente.config  # o dono pode ter mudado com #simultaneo
        lote.saidas, lote.estado = caixa.saidas, "enviando"
        self.repo.salvar_lote(lote)
        # Só depois de guardar as saídas: se cair antes, os arquivos continuam pendentes.
        self.repo.remover_midias_pendentes([p["id"] for p in pendentes])

    @staticmethod
    def _entregar_pendentes(agente: Agente, pendentes: list[dict[str, str]]) -> None:
        """O dono escreveu: a Meta volta a aceitar arquivos por 24 horas (spec 013)."""
        limite = agente.relogio.agora() - VALIDADE_MIDIA
        vencidos = []
        for ref in pendentes:
            if datetime.fromisoformat(ref["em"]) < limite:
                vencidos.append(f"{ref['nome']} ({ref['contato']})")
            else:
                agente.enviar_arquivo(ref)
        if vencidos:
            agente.canal.enviar_texto(
                agente.config.telefone_dono,
                "Arquivos com mais de 7 dias não puderam ser entregues. Eram de: "
                + ", ".join(dict.fromkeys(vencidos))
                + ". Se precisar, peça para enviarem de novo.",
            )

    @staticmethod
    def _chamar_pessoa(agente: Agente, lote: Lote) -> None:
        if lote.contato == agente.config.telefone_dono:
            agente.canal.enviar_texto(lote.contato, "Tive um erro ao tratar sua mensagem.")
            return
        agente.canal.enviar_texto(lote.contato, CHAMAR_PESSOA)
        nome = lote.mensagens[-1]["nome_perfil"]
        conversa = agente.repo.obter_conversa(lote.contato) or Conversa(contato=lote.contato)
        agente.passar_para_humano(conversa, "o agente teve um erro", nome)

    def _enviar_saidas(self, lote: Lote, ultima: bool) -> None:
        falhou: set[str] = set()
        # A resposta à cliente sai antes dos arquivos do dono, que demoram mais (spec 013).
        for saida in sorted(lote.saidas, key=lambda s: s["args"][0] != lote.contato):
            contato = saida["args"][0]
            if contato in falhou:
                continue  # mantém a ordem das mensagens de cada pessoa
            try:
                try:
                    _enviar(self.agente.canal, saida)
                except Exception:
                    if saida["tipo"] != "encaminhar_midia" or not ultima:
                        raise
                    log.exception("Arquivo não encaminhado no lote %s", lote.id)
                    self.agente.canal.enviar_texto(
                        contato,
                        f"{saida['midia']['legenda']}\n⚠️ O arquivo não chegou. "
                        "Peça para a cliente enviar de novo.",
                    )
            except Exception:  # noqa: BLE001 - tenta os outros contatos antes de desistir
                log.exception("Falha ao enviar resposta do lote %s", lote.id)
                falhou.add(contato)
                continue
            lote.saidas.remove(saida)
            self.repo.salvar_lote(lote)
        if lote.saidas and not ultima:
            raise FalhaNoEnvio(lote.id)
        if lote.saidas:
            log.error("Desisti de enviar %s resposta(s) do lote %s", len(lote.saidas), lote.id)
