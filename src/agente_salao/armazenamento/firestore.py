from __future__ import annotations

from typing import Any

from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore

from ..dominio import ConfiguracaoSalao, Conversa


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
