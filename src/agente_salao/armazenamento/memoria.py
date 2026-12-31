from __future__ import annotations

import threading
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

from ..dominio import ConfiguracaoSalao, Conversa, Lote
from . import COLECOES_DA_CLIENTE, chave_mensagem

ATRASO_TOLERADO = timedelta(seconds=60)


def juntar_lotes(atual: Lote | None, novo: Lote, agora: datetime) -> tuple[Lote, bool]:
    """Regra única para memória e Firestore: o lote que vale e se é preciso agendá-lo.

    Um lote que já devia ter sido respondido ficou para trás: é agendado de novo.
    """
    if not atual or atual.estado != "aguardando":
        return novo, True
    atual.mensagens += novo.mensagens
    if datetime.fromisoformat(atual.responder_em) < agora - ATRASO_TOLERADO:
        atual.responder_em, atual.agendado = novo.responder_em, False
    return atual, not atual.agendado


class RepositorioMemoria:
    def __init__(self) -> None:
        self.conversas: dict[str, dict[str, Any]] = {}
        self.configuracao: ConfiguracaoSalao | None = None
        self.processadas: dict[str, tuple[str, datetime]] = {}  # chave -> lote e quando
        self.convites: dict[str, dict[str, Any]] = {}
        self.registros: dict[str, dict[str, dict[str, Any]]] = {}
        self.acessos: dict[str, tuple[str, datetime]] = {}
        self.clientes_em: dict[str, datetime] = {}
        self.pendentes: dict[str, dict[str, str]] = {}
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

    def registrar_auditoria(self, acao: str, dados: dict[str, Any]) -> None:
        self.auditoria.append({"acao": acao, "em": datetime.now(UTC).isoformat(), **dados})

    def obter_nome_cliente(self, telefone: str) -> str | None:
        return self.clientes.get(telefone)

    def salvar_nome_cliente(self, telefone: str, nome: str) -> None:
        self.clientes[telefone] = nome
        self.clientes_em[telefone] = datetime.now(UTC)

    def registrar_ultima_mensagem(self, contato: str, quando: str) -> None:
        self.ultimas[contato] = quando

    def obter_ultima_mensagem(self, contato: str) -> str | None:
        return self.ultimas.get(contato)

    def receber(
        self, id_mensagem: str, novo: Lote, agora: datetime, juntar: bool = True
    ) -> tuple[Lote, bool] | None:
        chave = chave_mensagem(id_mensagem) if id_mensagem else ""
        with self._trava:
            if chave in self.processadas:
                antigo = self.obter_lote(self.processadas[chave][0])
                return (antigo, True) if antigo and not antigo.agendado else None
            lote, agendar = novo, True
            if juntar:
                atual = self.obter_lote(self.filas.get(novo.contato, ""))
                lote, agendar = juntar_lotes(atual, novo, agora)
                self.filas[lote.contato] = lote.id
            self.salvar_lote(lote)
            self.ultimas[lote.contato] = agora.isoformat()
            if chave:
                self.processadas[chave] = (lote.id, datetime.now(UTC))
            return lote, agendar

    def marcar_agendado(self, id_lote: str) -> None:
        with self._trava:
            if id_lote in self.lotes:
                self.lotes[id_lote]["agendado"] = True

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

    def guardar_midia_pendente(self, ref: dict[str, str]) -> None:
        self.pendentes[ref["id"]] = dict(ref)

    def midias_pendentes(self) -> list[dict[str, str]]:
        return sorted(self.pendentes.values(), key=lambda r: r["em"])

    def remover_midias_pendentes(self, ids: list[str]) -> None:
        for i in ids:
            self.pendentes.pop(i, None)

    def contatos(self) -> dict[str, datetime]:
        agora = datetime.now(UTC)
        telefones = [*self.clientes, *self.convites]
        vistos = {tel: self.clientes_em.get(tel, agora) for tel in telefones}
        for tel, d in self.conversas.items():
            em = d.get("atualizada_em")
            quando = datetime.fromisoformat(em) if em else agora
            vistos[tel] = max(quando, vistos.get(tel, quando))
        return vistos

    def apagar_contato(self, telefone: str) -> None:
        for registro in self.auditoria:
            for campo in ("contato", "cliente"):
                if registro.get(campo) == telefone:
                    del registro[campo]
        for colecao in (self.lotes, self.pendentes):
            for i in [i for i, d in colecao.items() if d["contato"] == telefone]:
                del colecao[i]
        for nome in COLECOES_DA_CLIENTE:
            for r in self.listar_registros(nome, telefone):
                self.remover_registro(nome, r["id"])
        for d in self.conversas.values():
            if d.get("procuracao_telefone") == telefone:
                d["procuracao_telefone"] = d["procuracao_nome"] = None
        for colecao in (
            self.filas,
            self.ultimas,
            self.convites,
            self.clientes,
            self.clientes_em,
            self.conversas,
        ):
            colecao.pop(telefone, None)

    def limpar_processadas(self, antes_de: datetime) -> None:
        self.processadas = {c: p for c, p in self.processadas.items() if p[1] >= antes_de}

    def guardar_acesso(self, chave: str, tipo: str, expira: datetime) -> None:
        self.acessos[chave] = (tipo, expira)

    def consumir_link(self, chave: str, agora: datetime) -> bool:
        with self._trava:
            tipo, expira = self.acessos.get(chave, ("", agora))
            if tipo != "link":
                return False
            del self.acessos[chave]
            return expira > agora

    def sessao_valida(self, chave: str, agora: datetime) -> bool:
        tipo, expira = self.acessos.get(chave, ("", agora))
        return tipo == "sessao" and expira > agora

    def apagar_acessos(self) -> None:
        self.acessos.clear()

    def limpar_acessos(self, agora: datetime) -> None:
        self.acessos = {c: a for c, a in self.acessos.items() if a[1] > agora}

    def listar_clientes(self) -> list[dict[str, Any]]:
        telefones = dict.fromkeys([*self.clientes, *self.convites])
        return [c for tel in telefones if (c := self.obter_cliente(tel))]

    def obter_cliente(self, telefone: str) -> dict[str, Any] | None:
        if telefone not in self.clientes and telefone not in self.convites:
            return None
        escolha = self.convites.get(telefone, {})
        campos = {c: escolha.get(c) for c in ("convites", "convites_em", "convites_perguntado_em")}
        return {"telefone": telefone, "nome": self.clientes.get(telefone, ""), **campos}

    def salvar_convites(self, telefone: str, aceita: bool | None, em: str) -> None:
        self.convites.setdefault(telefone, {}).update(convites=aceita, convites_em=em)

    def marcar_convites_perguntado(self, telefone: str, em: str) -> None:
        self.convites.setdefault(telefone, {}).update(convites_perguntado_em=em)

    def guardar_registro(self, colecao: str, id_registro: str, dados: dict[str, Any]) -> None:
        self.registros.setdefault(colecao, {})[id_registro] = deepcopy(dados)

    def obter_registro(self, colecao: str, id_registro: str) -> dict[str, Any] | None:
        return deepcopy(self.registros.get(colecao, {}).get(id_registro))

    def listar_registros(self, colecao: str, cliente: str = "") -> list[dict[str, Any]]:
        todos = deepcopy(list(self.registros.get(colecao, {}).values()))
        return [r for r in todos if not cliente or r["cliente"] == cliente]

    def remover_registro(self, colecao: str, id_registro: str) -> None:
        self.registros.get(colecao, {}).pop(id_registro, None)

    def conversas_com_humano(self) -> list[Conversa]:
        return [Conversa.de_dict(d) for d in self.conversas.values() if d["estado"] == "com_humano"]
