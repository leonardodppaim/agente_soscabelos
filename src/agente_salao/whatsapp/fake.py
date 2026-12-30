from __future__ import annotations


class CanalFake:
    """Guarda as mensagens enviadas em memória, para testes e desenvolvimento local."""

    def __init__(self) -> None:
        self.enviadas: list[tuple[str, str]] = []
        self.modelos: list[tuple[str, str, list[str]]] = []
        self.midias: dict[str, bytes] = {}
        self.digitando: list[str] = []
        self.encaminhadas: list[tuple[str, dict[str, str]]] = []

    def enviar_texto(self, contato: str, texto: str) -> None:
        self.enviadas.append((contato, texto))

    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None:
        self.modelos.append((contato, nome, parametros))

    def enviar_aviso(self, contato: str, nome: str, parametros: list[str], texto: str) -> None:
        self.enviar_modelo(contato, nome, parametros)

    def mostrar_digitando(self, id_mensagem: str) -> None:
        self.digitando.append(id_mensagem)

    def encaminhar_midia(self, contato: str, midia: dict[str, str]) -> None:
        self.encaminhadas.append((contato, midia))

    def baixar_midia(self, midia_id: str) -> bytes:
        if midia_id not in self.midias:
            raise KeyError(f"mídia {midia_id} não existe")
        return self.midias[midia_id]

    def textos_para(self, contato: str) -> list[str]:
        return [t for c, t in self.enviadas if c == contato]

    def ultimo_para(self, contato: str) -> str:
        textos = self.textos_para(contato)
        return textos[-1] if textos else ""
