from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..dominio import ConfiguracaoSalao, Conversa


class RepositorioMemoria:
    def __init__(self) -> None:
        self.conversas: dict[str, dict[str, Any]] = {}
        self.configuracao: ConfiguracaoSalao | None = None
        self.processadas: set[str] = set()
        self.auditoria: list[dict[str, Any]] = []
        self.clientes: dict[str, str] = {}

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
