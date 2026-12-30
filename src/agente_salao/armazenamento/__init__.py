"""Armazenamento auxiliar: conversas, clientes, configuração, auditoria e mensagens processadas."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

from ..dominio import ConfiguracaoSalao, Conversa, Lote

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

    # Arquivos que esperam o dono escrever (spec 013)
    def guardar_midia_pendente(self, ref: dict[str, str]) -> None: ...
    def midias_pendentes(self) -> list[dict[str, str]]: ...
    def remover_midias_pendentes(self, ids: list[str]) -> None: ...

    # Exclusão de dados (spec 014)
    def contatos(self) -> dict[str, datetime]:
        """Todos os contatos guardados e quando cada um deu o último sinal."""
        ...

    def apagar_contato(self, telefone: str) -> None:
        """Pode ser repetido: o cadastro sai por último, para uma falha no meio ser retomada."""
        ...

    def limpar_processadas(self, antes_de: datetime) -> None: ...

    # Espera antes de responder (spec 012)
    def registrar_ultima_mensagem(self, contato: str, quando: str) -> None: ...
    def obter_ultima_mensagem(self, contato: str) -> str | None: ...
    def juntar_ao_lote(self, novo: Lote, vencido_antes_de: str) -> tuple[Lote, bool]:
        """Junta as mensagens ao lote que o contato já tem esperando, ou guarda o novo.

        Devolve o lote e se é preciso agendar a resposta. Um lote que devia ter sido respondido
        antes de `vencido_antes_de` ficou para trás: é agendado de novo.
        """
        ...

    def obter_lote(self, id_lote: str) -> Lote | None: ...
    def iniciar_lote(self, id_lote: str) -> tuple[Lote, bool] | None:
        """Passa o lote para "processando". O bool diz se é a retomada de uma tentativa."""
        ...

    def salvar_lote(self, lote: Lote) -> None: ...
    def concluir_lote(self, id_lote: str) -> None: ...


def criar_repositorio(cfg: Configuracoes) -> Repositorio:
    if cfg.armazenamento == "firestore":
        from .firestore import RepositorioFirestore

        return RepositorioFirestore(cfg.firestore_projeto)
    from .memoria import RepositorioMemoria

    return RepositorioMemoria()
