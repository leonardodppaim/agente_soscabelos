"""Módulo 014 — Exclusão de dados: por prazo (rotina diária) ou a pedido da cliente."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from . import encomendas, pacotes
from .agente.textos import data_por_extenso
from .whatsapp.meta import normalizar_celular_br

if TYPE_CHECKING:
    from .agente.agente import Agente

log = logging.getLogger(__name__)
HISTORICO = timedelta(days=5 * 365)
FUTURO = timedelta(days=2 * 365)
PROCESSADAS = timedelta(days=30)


def pendencias(agente: Agente, telefone: str = "") -> list[str]:
    """O que a cliente ainda tem em aberto com o salão."""
    textos = [p for v in pacotes.ativas(agente, telefone) for p in pacotes.pendencias(v)]
    abertas = encomendas.abertas(agente, telefone)
    return textos + [f"encomenda de {encomendas.descrever(e)}" for e in abertas]


def _apagar_dados(agente: Agente, telefone: str) -> None:
    """Pode ser repetido: se parar no meio, a cliente continua na lista da próxima vez."""
    agora = agente.relogio.agora()
    agente.repo.apagar_contato(telefone)
    for ag in agente.cal.agendamentos_do_cliente(telefone, agora - HISTORICO):
        servico = agente.config.servico(ag.servico_id)
        agente.cal.anonimizar(ag.id_evento, servico.nome if servico else "Atendimento")


def apagar_antigos(agente: Agente, dias: int, maximo: int) -> int:
    agora = agente.relogio.agora()
    limite = agora - timedelta(days=dias)
    # A agenda vem primeiro: se ela falhar, ninguém é apagado.
    eventos = [
        e
        for e in agente.cal.agendamentos_entre(agora - HISTORICO, agora + FUTURO)
        if e.criado_pelo_agente and e.telefone
    ]
    ultimo: dict[str, datetime] = agente.repo.contatos()
    for e in eventos:
        ultimo[e.telefone] = max(e.fim, ultimo.get(e.telefone, e.fim))
    for v in [
        *agente.repo.listar_registros(pacotes.COLECAO),
        *agente.repo.listar_registros(encomendas.COLECAO),
    ]:
        tel, mexida = v["cliente"], datetime.fromisoformat(v["mexida_em"])
        ultimo[tel] = max(mexida, ultimo.get(tel, mexida))
    dono = agente.config.telefone_dono
    abertos = [*pacotes.ativas(agente), *encomendas.abertas(agente)]
    ficam = {dono} | {v["cliente"] for v in abertos}
    vencidos = [tel for tel, quando in ultimo.items() if quando < limite and tel not in ficam]
    agente.repo.limpar_processadas(agora - PROCESSADAS)
    agente.repo.limpar_acessos(agora)
    if len(vencidos) > maximo:
        log.error("Limpeza parada: %s contatos, acima do limite de %s", len(vencidos), maximo)
        if dono:
            motivo = (
                f"a limpeza automática ia apagar os dados de {len(vencidos)} clientes de uma vez "
                "e parou por segurança. Avise quem cuida do sistema"
            )
            agente._avisar_dono(f"Atenção: {motivo}.", "Sistema", "-", motivo)
        return 0
    apagados = 0
    for tel in vencidos:
        try:
            _apagar_dados(agente, tel)
            apagados += 1
        except Exception:  # noqa: BLE001 - tenta de novo amanhã
            log.exception("Falha ao apagar os dados de um contato")
    if apagados:
        agente.repo.registrar_auditoria(
            "dados_apagados", {"motivo": "prazo", "quantidade": apagados}
        )
    return apagados


def normalizar_telefone(texto: str) -> str:
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) in (10, 11):
        digitos = "55" + digitos
    return normalizar_celular_br(digitos)


def apagar_cliente(agente: Agente, telefone: str) -> None:
    _apagar_dados(agente, telefone)
    agente.repo.registrar_auditoria("dados_apagados", {"motivo": "pedido", "quantidade": 1})


def apagar_a_pedido(agente: Agente, pedido: str) -> str:
    """Comando #apagar do dono. Devolve a resposta para ele."""
    m = re.fullmatch(r"([\d\s()+.-]+?)\s*(sim)?[.!]?", pedido.strip(), re.IGNORECASE)
    tel = normalizar_telefone(m[1]) if m else ""
    if not tel:
        return "Use: #apagar <telefone>"
    if tel == agente.config.telefone_dono:
        return "Esse é o seu telefone. O comando apaga só dados de clientes."
    agora = agente.relogio.agora()
    eventos = agente.cal.agendamentos_do_cliente(tel, agora - HISTORICO)
    if not eventos and tel not in agente.repo.contatos():
        return f"Não encontrei dados guardados de {tel}."
    if futuro := next((e for e in eventos if e.fim > agora), None):
        return (
            f"{tel} tem horário marcado em {data_por_extenso(futuro.inicio.date())}, às "
            f"{futuro.inicio:%H:%M}. Cancele o horário na agenda antes de apagar os dados."
        )
    nome = agente.repo.obter_nome_cliente(tel) or (eventos[-1].nome_cliente if eventos else "")
    if not m[2]:
        em_aberto = pendencias(agente, tel)
        aviso = f"Atenção: ela ainda tem {', '.join(em_aberto)}. " if em_aberto else ""
        return (
            f"{aviso}Apagar todos os dados de {nome or 'cliente sem nome'} ({tel})? Não dá para "
            f"desfazer. Para confirmar, responda: #apagar {tel} SIM"
        )
    apagar_cliente(agente, tel)
    return f"Pronto: os dados de {tel} foram apagados."
