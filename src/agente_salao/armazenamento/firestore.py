from __future__ import annotations

from typing import Any

from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore

from ..dominio import ConfiguracaoSalao, Conversa, Lote
from .memoria import juntar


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

    def marcar_processada(self, id_mensagem: str) -> bool:
        try:
            self.db.collection("mensagens_processadas").document(id_mensagem).create(
                {"em": firestore.SERVER_TIMESTAMP}
            )
            return True
        except AlreadyExists:
            return False

    def registrar_auditoria(self, acao: str, dados: dict[str, Any]) -> None:
        self.db.collection("auditoria").add(
            {"acao": acao, "em": firestore.SERVER_TIMESTAMP, **dados}
        )

    def obter_nome_cliente(self, telefone: str) -> str | None:
        doc = self.db.collection("clientes").document(telefone).get()
        return (doc.to_dict() or {}).get("nome") if doc.exists else None

    def salvar_nome_cliente(self, telefone: str, nome: str) -> None:
        self.db.collection("clientes").document(telefone).set(
            {"nome": nome, "atualizado_em": firestore.SERVER_TIMESTAMP}
        )

    def registrar_ultima_mensagem(self, contato: str, quando: str) -> None:
        self.db.collection("ultimas_mensagens").document(contato).set({"em": quando})

    def obter_ultima_mensagem(self, contato: str) -> str | None:
        doc = self.db.collection("ultimas_mensagens").document(contato).get()
        return (doc.to_dict() or {}).get("em") if doc.exists else None

    def _lote(self, id_lote: str) -> firestore.DocumentReference:
        return self.db.collection("lotes").document(id_lote)

    def juntar_ao_lote(self, novo: Lote, vencido_antes_de: str) -> tuple[Lote, bool]:
        fila = self.db.collection("filas").document(novo.contato)

        @firestore.transactional
        def _juntar(transacao: firestore.Transaction) -> tuple[Lote, bool]:
            id_atual = (fila.get(transaction=transacao).to_dict() or {}).get("lote")
            dados = self._lote(id_atual).get(transaction=transacao).to_dict() if id_atual else None
            lote, agendar = juntar(Lote.de_dict(dados) if dados else None, novo, vencido_antes_de)
            transacao.set(self._lote(lote.id), lote.para_dict())
            transacao.set(fila, {"lote": lote.id})
            return lote, agendar

        return _juntar(self.db.transaction())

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
