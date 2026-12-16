from __future__ import annotations


class CanalFake:
    """Guarda as mensagens enviadas em memória, para testes e desenvolvimento local."""

    def __init__(self) -> None:
        self.enviadas: list[tuple[str, str]] = []
        self.modelos: list[tuple[str, str, list[str]]] = []

    def enviar_texto(self, contato: str, texto: str) -> None:
        self.enviadas.append((contato, texto))

    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None:
        self.modelos.append((contato, nome, parametros))

    def textos_para(self, contato: str) -> list[str]:
        return [t for c, t in self.enviadas if c == contato]

    def ultimo_para(self, contato: str) -> str:
        textos = self.textos_para(contato)
        return textos[-1] if textos else ""
