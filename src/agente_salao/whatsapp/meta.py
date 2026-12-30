from __future__ import annotations

import logging
import re
from typing import Any

import httpx

log = logging.getLogger(__name__)


class ErroEnvioWhatsApp(Exception):
    pass


class ErroMidiaWhatsApp(Exception):
    pass


LIMITE_MIDIA = 10 * 1024 * 1024  # o reconhecimento síncrono aceita até 10 MB
LIMITE_ENCAMINHAR = 32 * 1024 * 1024  # o arquivo passa pela memória do serviço (512 MB)
LIMITE_LEGENDA = 1024


def normalizar_celular_br(numero: str) -> str:
    """O webhook da Meta entrega celulares brasileiros sem o nono dígito (55 + DDD + 8 dígitos).

    Enviar para esse formato falha com o número de teste (erro 131030, destinatário fora da
    lista permitida), porque a lista guarda o número com o 9. Aqui o 9 é recolocado.
    """
    m = re.fullmatch(r"55(\d{2})([6-9]\d{7})", numero)
    return f"55{m.group(1)}9{m.group(2)}" if m else numero


class MetaCloudAPI:
    def __init__(
        self,
        token: str,
        phone_number_id: str,
        versao: str = "v24.0",
        idioma_modelo: str = "pt_BR",
        cliente: httpx.Client | None = None,
    ) -> None:
        if not token or not phone_number_id:
            raise ValueError("WHATSAPP_TOKEN e WHATSAPP_PHONE_NUMBER_ID são obrigatórios")
        self.url = f"https://graph.facebook.com/{versao}/{phone_number_id}/messages"
        self.url_base = f"https://graph.facebook.com/{versao}"
        self.idioma = idioma_modelo
        self.http = cliente or httpx.Client(
            timeout=15, headers={"Authorization": f"Bearer {token}"}
        )

    @staticmethod
    def _destino(contato: str) -> dict[str, str]:
        # Telefone (só dígitos) vai em "to"; identificador de usuário da Meta vai em "recipient".
        return (
            {"to": normalizar_celular_br(contato)} if contato.isdigit() else {"recipient": contato}
        )

    def _enviar(self, corpo: dict[str, Any]) -> None:
        resp = self.http.post(self.url, json={"messaging_product": "whatsapp", **corpo})
        if resp.status_code >= 400:
            log.error("Falha ao enviar WhatsApp: %s %s", resp.status_code, resp.text)
            raise ErroEnvioWhatsApp(resp.text)

    def enviar_texto(self, contato: str, texto: str) -> None:
        self._enviar({**self._destino(contato), "type": "text", "text": {"body": texto}})

    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None:
        self._enviar(
            {
                **self._destino(contato),
                "type": "template",
                "template": {
                    "name": nome,
                    "language": {"code": self.idioma},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [{"type": "text", "text": p} for p in parametros],
                        }
                    ],
                },
            }
        )

    def enviar_aviso(self, contato: str, nome: str, parametros: list[str], texto: str) -> None:
        try:
            self.enviar_modelo(contato, nome, parametros)
        except ErroEnvioWhatsApp:
            log.error("Modelo %s recusado; tentando o aviso como texto", nome)
            self.enviar_texto(contato, texto)

    def mostrar_digitando(self, id_mensagem: str) -> None:
        """Marca como lida e mostra "digitando..." até a resposta ou por 25 segundos."""
        self._enviar(
            {
                "status": "read",
                "message_id": id_mensagem,
                "typing_indicator": {"type": "text"},
            }
        )

    def baixar_midia(self, midia_id: str) -> bytes:
        return self._baixar(midia_id, LIMITE_MIDIA)[0]

    def encaminhar_midia(self, contato: str, midia: dict[str, str]) -> None:
        tipo = midia["tipo"]
        conteudo, mime = self._baixar(midia["midia_id"], LIMITE_ENCAMINHAR)
        nome = midia.get("arquivo") or tipo
        resp = self.http.post(
            self.url.removesuffix("/messages") + "/media",
            data={"messaging_product": "whatsapp", "type": mime},
            files={"file": (nome, conteudo, mime)},
            timeout=60,
        )
        if resp.status_code >= 400:
            raise ErroMidiaWhatsApp(f"envio do arquivo: {resp.status_code} {resp.text}")
        objeto = {"id": resp.json()["id"]}
        if tipo != "audio":  # áudio não aceita legenda
            objeto["caption"] = midia.get("legenda", "")[:LIMITE_LEGENDA]
        if tipo == "document":
            objeto["filename"] = nome
        self._enviar({**self._destino(contato), "type": tipo, tipo: objeto})

    def _baixar(self, midia_id: str, limite: int) -> tuple[bytes, str]:
        """Pede a URL temporária da mídia e baixa o arquivo (os dois pedidos levam o token)."""
        info = self.http.get(f"{self.url_base}/{midia_id}")
        if info.status_code >= 400:
            raise ErroMidiaWhatsApp(f"metadados da mídia: {info.status_code}")
        dados = info.json()
        if int(dados.get("file_size") or 0) > limite:
            raise ErroMidiaWhatsApp("mídia grande demais")
        arquivo = self.http.get(dados["url"], follow_redirects=True)
        if arquivo.status_code >= 400:
            raise ErroMidiaWhatsApp(f"download da mídia: {arquivo.status_code}")
        if len(arquivo.content) > limite:
            raise ErroMidiaWhatsApp("mídia grande demais")
        return arquivo.content, dados.get("mime_type") or "application/octet-stream"
