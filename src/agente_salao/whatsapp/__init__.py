"""Módulo 003 — Integração com o WhatsApp (API oficial da Meta)."""

from __future__ import annotations

import hashlib
import hmac
from typing import TYPE_CHECKING, Any, Protocol

from ..dominio import MensagemRecebida

if TYPE_CHECKING:
    from ..configuracoes import Configuracoes


class CanalMensagens(Protocol):
    def enviar_texto(self, contato: str, texto: str) -> None: ...
    def enviar_modelo(self, contato: str, nome: str, parametros: list[str]) -> None: ...
    def baixar_midia(self, midia_id: str) -> bytes: ...
    def encaminhar_midia(self, contato: str, midia: dict[str, str]) -> None:
        """Reenvia um arquivo recebido. `midia`: tipo, midia_id, arquivo e legenda (spec 013)."""
        ...

    def enviar_aviso(self, contato: str, nome: str, parametros: list[str], texto: str) -> None:
        """Modelo aprovado (vale fora das 24 horas); se a Meta recusar, tenta o texto."""
        ...

    def mostrar_digitando(self, id_mensagem: str) -> None: ...


TIPOS_COM_LEGENDA = ("image", "video", "document")


def assinatura_valida(corpo: bytes, cabecalho: str | None, app_secret: str) -> bool:
    if not cabecalho or not app_secret or not cabecalho.startswith("sha256="):
        return False
    esperado = hmac.new(app_secret.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, cabecalho.removeprefix("sha256="))


def _normalizar(numero: str) -> str:
    from .meta import normalizar_celular_br

    return normalizar_celular_br(numero)


def _detalhe(m: dict[str, Any]) -> str:
    """Localização vira link do mapa; contato vira nome e telefone."""
    local = m.get("location")
    if isinstance(local, dict) and "latitude" in local and "longitude" in local:
        mapa = f"https://maps.google.com/?q={local['latitude']},{local['longitude']}"
        return " ".join(p for p in (local.get("name"), local.get("address"), mapa) if p)
    contatos = m.get("contacts")
    partes = []
    for c in contatos if isinstance(contatos, list) else []:
        nome = (c.get("name") or {}).get("formatted_name", "")
        fones = [f.get("phone") or f.get("wa_id") or "" for f in c.get("phones") or []]
        partes.append(" ".join(p for p in (nome, *fones) if p))
    return "; ".join(p for p in partes if p)


def extrair_mensagens(payload: dict[str, Any]) -> list[MensagemRecebida]:
    """Lê o payload do webhook. Ignora status de entrega e outros eventos."""
    mensagens: list[MensagemRecebida] = []
    for entrada in payload.get("entry", []):
        for mudanca in entrada.get("changes", []):
            valor = mudanca.get("value", {})
            nomes: dict[str, str] = {}
            for c in valor.get("contacts", []):
                nome = c.get("profile", {}).get("name", "")
                for chave in ("wa_id", "user_id"):
                    if c.get(chave):
                        nomes[c[chave]] = nome
            for m in valor.get("messages", []):
                original = m.get("from") or m.get("from_user_id") or ""
                if not original:
                    continue
                contato = _normalizar(original) if original.isdigit() else original
                tipo = m.get("type", "")
                texto = m.get("text", {}).get("body", "") if tipo == "text" else ""
                if tipo == "button":
                    texto, tipo = m.get("button", {}).get("text", ""), "text"
                midia = m.get(tipo, {}) if tipo not in ("text", "button") else {}
                midia = midia if isinstance(midia, dict) else {}
                if tipo in TIPOS_COM_LEGENDA:
                    texto = midia.get("caption", "") or ""
                mensagens.append(
                    MensagemRecebida(
                        id=m.get("id", ""),
                        contato=contato,
                        texto=texto.strip(),
                        tipo=tipo,
                        nome_perfil=nomes.get(original, ""),
                        midia_id=str(midia.get("id", "")),
                        arquivo=str(midia.get("filename", "")),
                        detalhe=_detalhe(m),
                    )
                )
    return mensagens


def extrair_status_de_entrega(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Todos os status de entrega (sent, delivered, read, failed), sem o número completo."""
    return _status(payload, apenas_falhas=False)


def extrair_falhas_de_entrega(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Status de entrega com falha (a Meta aceita o envio e só depois avisa que falhou)."""
    return _status(payload, apenas_falhas=True)


def _status(payload: dict[str, Any], apenas_falhas: bool) -> list[dict[str, Any]]:
    falhas: list[dict[str, Any]] = []
    for entrada in payload.get("entry", []):
        for mudanca in entrada.get("changes", []):
            for st in mudanca.get("value", {}).get("statuses", []):
                if apenas_falhas and st.get("status") != "failed":
                    continue
                destino = str(st.get("recipient_id", ""))
                falhas.append(
                    {
                        "status": st.get("status"),
                        "destino_final": destino[-4:],
                        "digitos": len(destino),
                        "erros": [
                            {
                                "codigo": e.get("code"),
                                "titulo": e.get("title"),
                                "detalhe": (e.get("error_data") or {}).get("details"),
                            }
                            for e in st.get("errors", [])
                        ],
                    }
                )
    return falhas


def criar_canal(cfg: Configuracoes) -> CanalMensagens:
    if cfg.canal == "meta":
        from .meta import MetaCloudAPI

        return MetaCloudAPI(
            token=cfg.whatsapp_token,
            phone_number_id=cfg.whatsapp_phone_number_id,
            versao=cfg.whatsapp_api_versao,
            idioma_modelo=cfg.whatsapp_idioma_modelo,
        )
    from .fake import CanalFake

    return CanalFake()
