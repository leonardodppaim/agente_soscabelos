"""Google Cloud Speech-to-Text v2, reconhecimento síncrono (áudios de até 1 minuto)."""

from __future__ import annotations

import base64
import logging
from typing import Any

import httpx

from . import Transcricao

log = logging.getLogger(__name__)

ESCOPO = "https://www.googleapis.com/auth/cloud-platform"


class TranscritorGoogle:
    def __init__(
        self,
        projeto: str | None,
        idioma: str = "pt-BR",
        modelo: str = "long",
        cliente: httpx.Client | None = None,
        token: Any = None,
    ) -> None:
        self._credenciais = None
        if token is None:
            import google.auth

            self._credenciais, padrao = google.auth.default(scopes=[ESCOPO])
            projeto = projeto or padrao
        if not projeto:
            raise ValueError("Projeto do Google Cloud não encontrado para a transcrição")
        self.url = (
            f"https://speech.googleapis.com/v2/projects/{projeto}"
            "/locations/global/recognizers/_:recognize"
        )
        self.idioma, self.modelo = idioma, modelo
        self.http = cliente or httpx.Client(timeout=30)
        self._token_fixo = token

    def _token(self) -> str:
        if self._token_fixo is not None:
            return str(self._token_fixo)
        from google.auth.transport.requests import Request

        if not self._credenciais.valid:
            self._credenciais.refresh(Request())
        return self._credenciais.token

    def transcrever(self, audio: bytes) -> Transcricao | None:
        corpo = {
            "config": {
                "autoDecodingConfig": {},  # o WhatsApp manda OGG/Opus
                "languageCodes": [self.idioma],
                "model": self.modelo,
            },
            "content": base64.b64encode(audio).decode(),
        }
        try:
            resp = self.http.post(
                self.url, json=corpo, headers={"Authorization": f"Bearer {self._token()}"}
            )
            if resp.status_code >= 400:
                # Só o código: a resposta de erro não traz o áudio, mas evitamos qualquer conteúdo.
                log.error("Falha na transcrição: HTTP %s", resp.status_code)
                return None
            return self._converter(resp.json())
        except Exception:  # noqa: BLE001 - qualquer falha faz o áudio ir para o dono
            log.exception("Falha na transcrição")
            return None

    @staticmethod
    def _converter(d: dict[str, Any]) -> Transcricao:
        partes, confiancas = [], []
        for r in d.get("results", []):
            alts = r.get("alternatives") or []
            if not alts or not alts[0].get("transcript"):
                continue
            partes.append(alts[0]["transcript"].strip())
            # 0 significa "não informado" na API
            if alts[0].get("confidence"):
                confiancas.append(float(alts[0]["confidence"]))
        confianca = min(confiancas) if confiancas else None
        return Transcricao(" ".join(p for p in partes if p), confianca)
