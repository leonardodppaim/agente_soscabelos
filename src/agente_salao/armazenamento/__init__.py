"""Armazenamento auxiliar: conversas, clientes, configuração, auditoria e mensagens processadas."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from ..dominio import ConfiguracaoSalao, Conversa

if TYPE_CHECKING:
    from ..configuracoes import Configuracoes


class Repositorio(Protocol):
    def obter_conversa(self, contato: str) -> Conversa | None: ...
    def salvar_conversa(self, conversa: Conversa) -> None: ...
    def obter_configuracao(self) -> ConfiguracaoSalao | None: ...
    def salvar_configuracao(self, config: ConfiguracaoSalao) -> None: ...
    def marcar_processada(self, id_mensagem: str) -> bool:
        """Retorna False se a mensagem já tinha sido processada."""
        ...

    def registrar_auditoria(self, acao: str, dados: dict[str, Any]) -> None: ...
    def obter_nome_cliente(self, telefone: str) -> str | None: ...
    def salvar_nome_cliente(self, telefone: str, nome: str) -> None: ...


def criar_repositorio(cfg: Configuracoes) -> Repositorio:
    if cfg.armazenamento == "firestore":
        from .firestore import RepositorioFirestore

        return RepositorioFirestore(cfg.firestore_projeto)
    from .memoria import RepositorioMemoria

    return RepositorioMemoria()
