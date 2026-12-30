"""Módulo 016 — Pacotes: vendas, sessões usadas, parcelas e o lembrete antes do vencimento."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from .agente.textos import data_por_extenso, reais

if TYPE_CHECKING:
    from .agente.agente import Agente, Turno

log = logging.getLogger(__name__)

COLECAO = "vendas"
FORMAS = ("pix", "dinheiro", "cartao")
MAX_FALHAS = 3


def restantes(venda: dict[str, Any]) -> int:
    return venda["sessoes"] - len(venda["usadas"])


def em_aberto(venda: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in venda["parcelas"] if not p["paga_em"]]


def ativas(agente: Agente, telefone: str = "") -> list[dict[str, Any]]:
    """Vendas com sessão a usar ou parcela a pagar, da mais antiga para a mais nova."""
    vendas = agente.repo.listar_registros(COLECAO, telefone)
    return sorted((v for v in vendas if restantes(v) or em_aberto(v)), key=lambda v: v["em"])


def pendencias(venda: dict[str, Any]) -> list[str]:
    textos = []
    if n := restantes(venda):
        textos.append(f"{n} {'sessão' if n == 1 else 'sessões'} do pacote {venda['pacote']}")
    if n := len(em_aberto(venda)):
        aberto = "parcela em aberto" if n == 1 else "parcelas em aberto"
        textos.append(f"{n} {aberto} do pacote {venda['pacote']}")
    return textos


# ---------------------------------------------------------------- conversa
def consultar(agente: Agente, t: Turno) -> None:
    """Só os dados da própria cliente, como estão no painel."""
    vendas = ativas(agente, t.cliente_tel)
    t.conversa.falhas = 0
    if not vendas:
        if t.pelo_dono:
            t.dizer("Não há pacote em aberto para essa cliente.")
            return
        t.dizer(
            "Não encontrei pacote em aberto no seu nome. Vou chamar o responsável do salão "
            "para conferir com você."
        )
        agente.passar_para_humano(
            t.conversa, "a cliente perguntou de um pacote que não está no painel", t.cliente_nome
        )
        return
    linhas = []
    for v in vendas:
        partes = [f"{v['pacote']}: restam {restantes(v)} de {v['sessoes']} sessões."]
        if abertas := em_aberto(v):
            p = min(abertas, key=lambda p: p["vence"])
            vence = data_por_extenso(date.fromisoformat(p["vence"]))
            partes.append(f"Próxima parcela: {reais(p['valor'])}, com vencimento em {vence}.")
        else:
            partes.append("Todas as parcelas estão pagas.")
        linhas.append(" ".join(partes))
    t.dizer("\n".join(linhas))


def parece_comprovante(agente: Agente, t: Turno) -> bool:
    """Foto ou documento sem um pedido claro, de quem tem parcela em aberto."""
    return (
        t.com_arquivo
        and not t.pelo_dono
        and any(em_aberto(v) for v in agente.repo.listar_registros(COLECAO, t.cliente_tel))
    )


def lembrada_ha_pouco(agente: Agente, telefone: str) -> bool:
    """Para um "ok" ao lembrete não receber "não tenho nada pendente"."""
    desde = (agente.relogio.agora() - timedelta(days=3)).isoformat()
    return any(
        (p["lembrada_em"] or "") >= desde
        for v in agente.repo.listar_registros(COLECAO, telefone)
        for p in em_aberto(v)
    )


# ---------------------------------------------------------------- lembrete
def enviar_lembretes_de_parcela(agente: Agente, modelo: str) -> int:
    from .avisos import avisar_cliente

    cfg = agente.config
    if not cfg.lembrete_parcela or not cfg.chave_pix:
        return 0
    agora = agente.relogio.agora()
    feitos = falhas = 0
    for venda in agente.repo.listar_registros(COLECAO):
        if datetime.fromisoformat(venda["em"]).date() == agora.date():
            continue  # combinou hoje: não precisa de lembrete
        for p in em_aberto(venda):
            faltam = (date.fromisoformat(p["vence"]) - agora.date()).days
            # Vencida não gera cobrança automática: o dono vê no painel e decide.
            if p["lembrada_em"] or not 0 <= faltam <= cfg.dias_lembrete_parcela:
                continue
            tel = venda["cliente"]
            if agente._carregar_conversa(tel).estado != "livre":
                continue
            nome = (agente.repo.obter_nome_cliente(tel) or "cliente").split(" ")[0]
            vence = data_por_extenso(date.fromisoformat(p["vence"]))
            # Guardado antes: numa falha no meio, é melhor faltar um lembrete do que repetir.
            p["lembrada_em"] = agora.isoformat()
            agente.repo.guardar_registro(COLECAO, venda["id"], venda)
            try:
                avisar_cliente(
                    agente,
                    tel,
                    f"Olá, {nome}! Passando para lembrar com carinho: a parcela de "
                    f"{reais(p['valor'])} do pacote {venda['pacote']} vence em {vence}. "
                    f"A chave Pix do salão é {cfg.chave_pix}. Se já pagou, pode desconsiderar 💛",
                    modelo,
                    [nome, reais(p["valor"]), venda["pacote"], vence, cfg.chave_pix],
                )
            except Exception:  # noqa: BLE001
                log.exception("Falha ao enviar um lembrete de parcela")
                p["lembrada_em"] = None
                agente.repo.guardar_registro(COLECAO, venda["id"], venda)
                falhas += 1
                if falhas >= MAX_FALHAS:
                    return feitos
                continue
            agente.repo.registrar_auditoria("lembrete_parcela", {"cliente": tel})
            feitos += 1
    return feitos
