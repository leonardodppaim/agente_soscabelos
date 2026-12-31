from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from google.api_core.exceptions import NotFound
from google.cloud import firestore

from ..dominio import ConfiguracaoSalao, Conversa, Lote
from . import COLECOES_DA_CLIENTE, chave_mensagem
from .memoria import juntar_lotes


class RepositorioFirestore:
    def __init__(self, projeto: str | None = None) -> None:
        self.db = firestore.Client(project=projeto)

    def obter_conversa(self, contato: str) -> Conversa | None:
        doc = self.db.collection("conversas").document(contato).get()
        return Conversa.de_dict(doc.to_dict()) if doc.exists else None

    def salvar_conversa(self, conversa: Conversa) -> None:
        self.db.collection("conversas").document(conversa.contato).set(conversa.para_dict())

    def obter_configuracao(self) -> ConfiguracaoSalao | None:
        doc = self.db.collection("configuracao").document("salao").get()
        return ConfiguracaoSalao.model_validate(doc.to_dict()) if doc.exists else None

    def salvar_configuracao(self, config: ConfiguracaoSalao) -> None:
        dados = config.model_dump(mode="json", exclude={"telefone_dono"})
        self.db.collection("configuracao").document("salao").set(dados)

    def registrar_auditoria(self, acao: str, dados: dict[str, Any]) -> None:
        self.db.collection("auditoria").add(
            {"acao": acao, "em": firestore.SERVER_TIMESTAMP, **dados}
        )

    def obter_nome_cliente(self, telefone: str) -> str | None:
        doc = self.db.collection("clientes").document(telefone).get()
        return (doc.to_dict() or {}).get("nome") if doc.exists else None

    def salvar_nome_cliente(self, telefone: str, nome: str) -> None:
        self.db.collection("clientes").document(telefone).set(
            {"nome": nome, "atualizado_em": firestore.SERVER_TIMESTAMP}, merge=True
        )

    def registrar_ultima_mensagem(self, contato: str, quando: str) -> None:
        self.db.collection("ultimas_mensagens").document(contato).set({"em": quando})

    def obter_ultima_mensagem(self, contato: str) -> str | None:
        doc = self.db.collection("ultimas_mensagens").document(contato).get()
        return (doc.to_dict() or {}).get("em") if doc.exists else None

    def _lote(self, id_lote: str) -> firestore.DocumentReference:
        return self.db.collection("lotes").document(id_lote)

    def receber(
        self, id_mensagem: str, novo: Lote, agora: datetime, juntar: bool = True
    ) -> tuple[Lote, bool] | None:
        marca = None
        if id_mensagem:
            chave = chave_mensagem(id_mensagem)
            marca = self.db.collection("mensagens_processadas").document(chave)
        fila = self.db.collection("filas").document(novo.contato)
        ultima = self.db.collection("ultimas_mensagens").document(novo.contato)

        def ler_lote(transacao: firestore.Transaction, id_lote: str | None) -> Lote | None:
            dados = self._lote(id_lote).get(transaction=transacao).to_dict() if id_lote else None
            return Lote.de_dict(dados) if dados else None

        @firestore.transactional
        def _receber(transacao: firestore.Transaction) -> tuple[Lote, bool] | None:
            # O Firestore exige todas as leituras antes da primeira gravação.
            recebida = marca.get(transaction=transacao).to_dict() if marca else None
            if recebida:
                antigo = ler_lote(transacao, recebida["lote"])
                return (antigo, True) if antigo and not antigo.agendado else None
            lote, agendar = novo, True
            if juntar:
                id_atual = (fila.get(transaction=transacao).to_dict() or {}).get("lote")
                lote, agendar = juntar_lotes(ler_lote(transacao, id_atual), novo, agora)
                transacao.set(fila, {"lote": lote.id})
            transacao.set(self._lote(lote.id), lote.para_dict())
            transacao.set(ultima, {"em": agora.isoformat()})
            if marca:
                transacao.set(marca, {"lote": lote.id, "em": firestore.SERVER_TIMESTAMP})
            return lote, agendar

        return _receber(self.db.transaction())

    def marcar_agendado(self, id_lote: str) -> None:
        try:
            self._lote(id_lote).update({"agendado": True})
        except NotFound:
            pass  # a tarefa foi mais rápida e já respondeu

    def obter_lote(self, id_lote: str) -> Lote | None:
        doc = self._lote(id_lote).get()
        return Lote.de_dict(doc.to_dict()) if doc.exists else None

    def iniciar_lote(self, id_lote: str) -> tuple[Lote, bool] | None:
        ref = self._lote(id_lote)

        @firestore.transactional
        def _iniciar(transacao: firestore.Transaction) -> tuple[Lote, bool] | None:
            dados = ref.get(transaction=transacao).to_dict()
            if not dados:
                return None
            lote = Lote.de_dict(dados)
            retomada = lote.estado != "aguardando"
            if not retomada:
                lote.estado = "processando"
                transacao.update(ref, {"estado": lote.estado})
            return lote, retomada

        return _iniciar(self.db.transaction())

    def salvar_lote(self, lote: Lote) -> None:
        self._lote(lote.id).set(lote.para_dict())

    def concluir_lote(self, id_lote: str) -> None:
        self._lote(id_lote).delete()

    # ------------------------------------------------------------------ arquivos pendentes (013)
    def guardar_midia_pendente(self, ref: dict[str, str]) -> None:
        self.db.collection("midias_pendentes").document(ref["id"]).set(ref)

    def midias_pendentes(self) -> list[dict[str, str]]:
        docs = self.db.collection("midias_pendentes").stream()
        return sorted((d.to_dict() for d in docs), key=lambda r: r["em"])

    def remover_midias_pendentes(self, ids: list[str]) -> None:
        for i in ids:
            self.db.collection("midias_pendentes").document(i).delete()

    # ------------------------------------------------------------------ exclusão de dados (014)
    def contatos(self) -> dict[str, datetime]:
        vistos: dict[str, datetime] = {}
        for doc in self.db.collection("clientes").stream():
            vistos[doc.id] = (doc.to_dict() or {}).get("atualizado_em") or doc.update_time
        for doc in self.db.collection("conversas").stream():
            em = (doc.to_dict() or {}).get("atualizada_em")
            quando = datetime.fromisoformat(em) if em else doc.update_time
            vistos[doc.id] = max(quando, vistos.get(doc.id, quando))
        return vistos

    def apagar_contato(self, telefone: str) -> None:
        for campo in ("contato", "cliente"):
            for doc in self._onde("auditoria", campo, telefone):
                doc.reference.update({campo: firestore.DELETE_FIELD})
        for colecao in ("lotes", "midias_pendentes"):
            self._apagar(self._onde(colecao, "contato", telefone))
        for colecao in COLECOES_DA_CLIENTE:
            self._apagar(self._onde(colecao, "cliente", telefone))
        for doc in self._onde("conversas", "procuracao_telefone", telefone):
            doc.reference.update({"procuracao_telefone": None, "procuracao_nome": None})
        for colecao in ("filas", "ultimas_mensagens", "clientes", "conversas"):
            self.db.collection(colecao).document(telefone).delete()

    def limpar_processadas(self, antes_de: datetime) -> None:
        filtro = firestore.FieldFilter("em", "<", antes_de.astimezone(UTC))
        self._apagar(self.db.collection("mensagens_processadas").where(filter=filtro).stream())

    def _onde(self, colecao: str, campo: str, valor: str) -> list[firestore.DocumentSnapshot]:
        filtro = firestore.FieldFilter(campo, "==", valor)
        return list(self.db.collection(colecao).where(filter=filtro).stream())

    def _apagar(self, docs: Iterable[firestore.DocumentSnapshot]) -> None:
        lote, n = self.db.batch(), 0
        for doc in docs:
            lote.delete(doc.reference)
            n += 1
            if n % 400 == 0:  # o Firestore aceita até 500 por vez
                lote.commit()
                lote = self.db.batch()
        lote.commit()

    # ------------------------------------------------------------------ painel (007)
    def guardar_acesso(self, chave: str, tipo: str, expira: datetime) -> None:
        self.db.collection("acessos").document(chave).set(
            {"tipo": tipo, "expira": expira.astimezone(UTC)}
        )

    def consumir_link(self, chave: str, agora: datetime) -> bool:
        ref = self.db.collection("acessos").document(chave)

        @firestore.transactional
        def _consumir(transacao: firestore.Transaction) -> bool:
            dados = ref.get(transaction=transacao).to_dict()
            if not dados or dados["tipo"] != "link":
                return False
            transacao.delete(ref)
            return dados["expira"] > agora

        return _consumir(self.db.transaction())

    def sessao_valida(self, chave: str, agora: datetime) -> bool:
        dados = self.db.collection("acessos").document(chave).get().to_dict()
        return bool(dados and dados["tipo"] == "sessao" and dados["expira"] > agora)

    def apagar_acessos(self) -> None:
        self._apagar(self.db.collection("acessos").stream())

    def limpar_acessos(self, agora: datetime) -> None:
        filtro = firestore.FieldFilter("expira", "<=", agora.astimezone(UTC))
        self._apagar(self.db.collection("acessos").where(filter=filtro).stream())

    @staticmethod
    def _cliente(doc: firestore.DocumentSnapshot) -> dict[str, Any]:
        d = doc.to_dict() or {}
        campos = {c: d.get(c) for c in ("convites", "convites_em", "convites_perguntado_em")}
        return {"telefone": doc.id, "nome": d.get("nome", ""), **campos}

    def listar_clientes(self) -> list[dict[str, Any]]:
        return [self._cliente(d) for d in self.db.collection("clientes").stream()]

    def obter_cliente(self, telefone: str) -> dict[str, Any] | None:
        doc = self.db.collection("clientes").document(telefone).get()
        return self._cliente(doc) if doc.exists else None

    def salvar_convites(self, telefone: str, aceita: bool | None, em: str) -> None:
        self.db.collection("clientes").document(telefone).set(
            {
                "convites": aceita,
                "convites_em": em,
                "atualizado_em": firestore.SERVER_TIMESTAMP,
            },
            merge=True,
        )

    def marcar_convites_perguntado(self, telefone: str, em: str) -> None:
        self.db.collection("clientes").document(telefone).set(
            {"convites_perguntado_em": em, "atualizado_em": firestore.SERVER_TIMESTAMP}, merge=True
        )

    # ------------------------------------------------------------------ registros da cliente
    def guardar_registro(self, colecao: str, id_registro: str, dados: dict[str, Any]) -> None:
        self.db.collection(colecao).document(id_registro).set(dados)

    def obter_registro(self, colecao: str, id_registro: str) -> dict[str, Any] | None:
        return self.db.collection(colecao).document(id_registro).get().to_dict()

    def listar_registros(self, colecao: str, cliente: str = "") -> list[dict[str, Any]]:
        if cliente:
            return [d.to_dict() for d in self._onde(colecao, "cliente", cliente)]
        return [d.to_dict() for d in self.db.collection(colecao).stream()]

    def remover_registro(self, colecao: str, id_registro: str) -> None:
        self.db.collection(colecao).document(id_registro).delete()

    def conversas_com_humano(self) -> list[Conversa]:
        docs = self._onde("conversas", "estado", "com_humano")
        return [Conversa.de_dict(d.to_dict()) for d in docs]
