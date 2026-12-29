from __future__ import annotations

import threading
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from ..dominio import ConfiguracaoSalao, Conversa, Lote


def juntar(atual: Lote | None, novo: Lote, vencido_antes_de: str) -> tuple[Lote, bool]:
    """Regra única para memória e Firestore. As datas ISO estão sempre no mesmo fuso."""
    if not atual or atual.estado != "aguardando":
        return novo, True
    atual.mensagens += novo.mensagens
    if datetime.fromisoformat(atual.responder_em) < datetime.fromisoformat(vencido_antes_de):
        atual.responder_em = novo.responder_em
        return atual, True
    return atual, False


class RepositorioMemoria:
    def __init__(self) -> None:
        self.conversas: dict[str, dict[str, Any]] = {}
        self.configuracao: ConfiguracaoSalao | None = None
        self.processadas: set[str] = set()
        self.auditoria: list[dict[str, Any]] = []
        self.clientes: dict[str, str] = {}
        self.ultimas: dict[str, str] = {}
        self.lotes: dict[str, dict[str, Any]] = {}
        self.filas: dict[str, str] = {}  # contato -> lote em espera
        self._trava = threading.Lock()

    def obter_conversa(self, contato: str) -> Conversa | None:
        d = self.conversas.get(contato)
        return Conversa.de_dict(d) if d else None

    def salvar_conversa(self, conversa: Conversa) -> None:
        self.conversas[conversa.contato] = conversa.para_dict()

    def obter_configuracao(self) -> ConfiguracaoSalao | None:
        return self.configuracao

    def salvar_configuracao(self, config: ConfiguracaoSalao) -> None:
        self.configuracao = config

    def marcar_processada(self, id_mensagem: str) -> bool:
        if id_mensagem in self.processadas:
            return False
        self.processadas.add(id_mensagem)
        return True

    def registrar_auditoria(self, acao: str, dados: dict[str, Any]) -> None:
        self.auditoria.append({"acao": acao, "em": datetime.now(UTC).isoformat(), **dados})

    def obter_nome_cliente(self, telefone: str) -> str | None:
        return self.clientes.get(telefone)

    def salvar_nome_cliente(self, telefone: str, nome: str) -> None:
        self.clientes[telefone] = nome

    def registrar_ultima_mensagem(self, contato: str, quando: str) -> None:
        self.ultimas[contato] = quando

    def obter_ultima_mensagem(self, contato: str) -> str | None:
        return self.ultimas.get(contato)

    def juntar_ao_lote(self, novo: Lote, vencido_antes_de: str) -> tuple[Lote, bool]:
        with self._trava:
            atual = self.lotes.get(self.filas.get(novo.contato, ""))
            lote, agendar = juntar(Lote.de_dict(atual) if atual else None, novo, vencido_antes_de)
            self.lotes[lote.id] = deepcopy(lote.para_dict())
            self.filas[lote.contato] = lote.id
            return lote, agendar

    def obter_lote(self, id_lote: str) -> Lote | None:
        d = self.lotes.get(id_lote)
        return Lote.de_dict(deepcopy(d)) if d else None

    def iniciar_lote(self, id_lote: str) -> tuple[Lote, bool] | None:
        with self._trava:
            lote = self.obter_lote(id_lote)
            if not lote:
                return None
            retomada = lote.estado != "aguardando"
            if not retomada:
                lote.estado = "processando"
                self.salvar_lote(lote)
            return lote, retomada

    def salvar_lote(self, lote: Lote) -> None:
        self.lotes[lote.id] = deepcopy(lote.para_dict())

    def concluir_lote(self, id_lote: str) -> None:
        self.lotes.pop(id_lote, None)
