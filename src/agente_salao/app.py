"""Aplicação FastAPI: webhook do WhatsApp, rotina de lembretes e saúde."""

from __future__ import annotations

import hmac
import json
import logging
from dataclasses import dataclass

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from .agente.agente import Agente
from .agente.interpretador import GeminiInterpretador, Interpretador, InterpretadorRegras
from .armazenamento import Repositorio, criar_repositorio
from .avisos import rodar_avisos
from .calendario import criar_calendario
from .configuracao import ler_configuracao
from .configuracoes import Configuracoes, obter_configuracoes
from .espera import Atendente
from .exclusao import apagar_antigos
from .lembretes import enviar_lembretes
from .painel import registrar_painel
from .privacidade import pagina_privacidade
from .relogio import RelogioSistema
from .simulador import registrar_simulador
from .tarefas import MAX_TENTATIVAS, criar_agendador
from .transcricao import criar_transcritor
from .whatsapp import (
    assinatura_valida,
    criar_canal,
    extrair_mensagens,
    extrair_status_de_entrega,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("agente_salao")


@dataclass
class Dependencias:
    cfg: Configuracoes
    agente: Agente
    repo: Repositorio
    atendente: Atendente | None = None

    def __post_init__(self) -> None:
        if self.atendente is None:
            agendador = criar_agendador(self.cfg)
            self.atendente = Atendente(self.agente, self.repo, self.cfg, agendador)


def montar_dependencias(cfg: Configuracoes) -> Dependencias:
    repo = criar_repositorio(cfg)
    config = repo.obter_configuracao() or ler_configuracao(cfg.config_salao_arquivo)
    if cfg.telefone_dono:
        config = config.model_copy(update={"telefone_dono": cfg.telefone_dono})
    interpretador: Interpretador = (
        GeminiInterpretador(cfg.gemini_api_key, cfg.gemini_modelo)
        if cfg.interpretador == "gemini"
        else InterpretadorRegras()
    )
    agente = Agente(
        config,
        criar_calendario(cfg),
        criar_canal(cfg),
        repo,
        interpretador,
        RelogioSistema(config.fuso),
        criar_transcritor(cfg),
        cfg.transcricao_confianca_minima,
        cfg.whatsapp_modelo_aviso_dono,
        cfg.url_servico,
    )
    return Dependencias(cfg, agente, repo)


def criar_app(dependencias: Dependencias | None = None) -> FastAPI:
    app = FastAPI(title="Agente de Agendamento do Salão")
    estado: dict[str, Dependencias] = {}

    def deps() -> Dependencias:
        if "d" not in estado:
            estado["d"] = dependencias or montar_dependencias(obter_configuracoes())
        return estado["d"]

    @app.get("/saude")
    def saude() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/privacidade", response_class=HTMLResponse)
    @app.get("/exclusao-de-dados", response_class=HTMLResponse)
    def privacidade() -> str:
        return pagina_privacidade(deps().agente.config)

    @app.get("/webhook/whatsapp", response_class=PlainTextResponse)
    def verificar(
        modo: str = Query("", alias="hub.mode"),
        token: str = Query("", alias="hub.verify_token"),
        desafio: str = Query("", alias="hub.challenge"),
    ) -> str:
        esperado = deps().cfg.whatsapp_verify_token
        if modo == "subscribe" and esperado and hmac.compare_digest(token, esperado):
            return desafio
        raise HTTPException(status_code=403, detail="token de verificação inválido")

    @app.post("/webhook/whatsapp")
    async def receber(
        request: Request, x_hub_signature_256: str | None = Header(default=None)
    ) -> dict[str, int]:
        d = deps()
        corpo = await request.body()
        if not assinatura_valida(corpo, x_hub_signature_256, d.cfg.whatsapp_app_secret):
            log.warning("Webhook recusado: assinatura inválida")
            raise HTTPException(status_code=401, detail="assinatura inválida")
        try:
            payload = json.loads(corpo)
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail="JSON inválido") from e
        for st in extrair_status_de_entrega(payload):
            nivel = logging.ERROR if st["status"] == "failed" else logging.INFO
            rotulo = "Falha de entrega" if st["status"] == "failed" else "Status de entrega"
            log.log(nivel, "%s no WhatsApp: %s", rotulo, json.dumps(st, ensure_ascii=False))
        processadas = falhas = 0
        for msg in extrair_mensagens(payload):
            try:
                processadas += d.atendente.receber(msg)
            except Exception:  # noqa: BLE001 - trata as outras antes de pedir o reenvio
                log.exception("Erro ao processar mensagem %s", msg.id)
                falhas += 1
        if falhas:
            # O que deu certo já está marcado como recebido; do reenvio, só o resto conta.
            raise HTTPException(status_code=500, detail="reenviar")
        return {"processadas": processadas}

    def checar_tarefa(token: str | None) -> Dependencias:
        d = deps()
        esperado = d.cfg.tarefa_token
        if not esperado or not token or not hmac.compare_digest(token, esperado):
            raise HTTPException(status_code=401, detail="token inválido")
        return d

    @app.post("/tarefas/lembretes")
    def lembretes(x_tarefa_token: str | None = Header(default=None)) -> dict[str, int]:
        d = checar_tarefa(x_tarefa_token)
        with d.atendente.trava:
            return {"enviados": enviar_lembretes(d.agente, d.cfg.whatsapp_modelo_lembrete)}

    @app.post("/tarefas/avisos")
    def avisos(x_tarefa_token: str | None = Header(default=None)) -> dict[str, int]:
        d = checar_tarefa(x_tarefa_token)
        with d.atendente.trava:
            return rodar_avisos(d.agente, d.cfg)

    @app.post("/tarefas/limpeza")
    def limpeza(x_tarefa_token: str | None = Header(default=None)) -> dict[str, int]:
        d = checar_tarefa(x_tarefa_token)
        with d.atendente.trava:
            n = apagar_antigos(d.agente, d.cfg.retencao_dias, d.cfg.retencao_max_por_dia)
        return {"apagados": n}

    @app.post("/tarefas/digitando/{id_lote}")
    def digitando(
        id_lote: str, x_tarefa_token: str | None = Header(default=None)
    ) -> dict[str, bool]:
        checar_tarefa(x_tarefa_token).atendente.digitando(id_lote)
        return {"ok": True}

    @app.post("/tarefas/responder/{id_lote}")
    def responder(
        id_lote: str,
        x_tarefa_token: str | None = Header(default=None),
        x_cloudtasks_taskretrycount: int = Header(default=0),
    ) -> dict[str, bool]:
        d = checar_tarefa(x_tarefa_token)
        ultima = x_cloudtasks_taskretrycount >= MAX_TENTATIVAS - 1
        try:
            d.atendente.responder(id_lote, ultima=ultima)
        except Exception as e:  # noqa: BLE001 - com erro, o Cloud Tasks tenta de novo
            log.exception("Falha ao responder o lote %s", id_lote)
            raise HTTPException(status_code=503, detail="tentar de novo") from e
        return {"ok": True}

    registrar_simulador(app, deps)
    registrar_painel(app, deps)
    return app


app = criar_app()
