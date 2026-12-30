"""Módulo 015 — Lembrete de retoque: autorização da cliente, convites e respostas."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from .agente.textos import normalizar

if TYPE_CHECKING:
    from .agente.agente import Agente, Turno
    from .dominio import Agendamento, Conversa, Interpretacao

log = logging.getLogger(__name__)

COLECAO = "convites_enviados"
ANTECEDENCIA = 7  # dias antes do prazo
ATRASO_MAXIMO = 30  # dias depois do prazo: mais tarde que isso, já não é "perto da hora"
INTERVALO = timedelta(days=30)  # entre dois convites para a mesma cliente
MAX_POR_DIA = 20
MAX_FALHAS = 3
RESPOSTA = timedelta(days=7)  # até quando "sim" vale como resposta ao convite

PERGUNTA = (
    "\n\nPosso te avisar por aqui quando estiver perto da hora do próximo retoque? "
    "Responda SIM ou NÃO."
)
PAROU = "Pronto, você não vai mais receber convites. Se mudar de ideia, é só falar com o salão 😊"

_PARAR = re.compile(
    r"\b(par[ae]r?|nao (quero|precisa|me)|cancel\w*|sair|tir[ae]r?|remov\w*|chega)\b.{0,40}"
    r"\b(convites?|propagandas?|promoc\w+|avisos? (de|do) retoque|"
    r"receber (mensage[mn]s?|avisos?))\b"
)
_SO_PARAR = re.compile(r"(parar|pare|sair|stop)")
_QUERO = re.compile(r"(quero|queria|claro|aceito|bora|com certeza|gostaria|vamos)\b")


# ---------------------------------------------------------------- autorização
def separar_parar(texto: str) -> tuple[bool, str]:
    """Pedido para parar de receber convites, reconhecido sem IA, e o que sobrou da mensagem."""
    linhas = texto.splitlines()
    resto = [
        x
        for x in linhas
        if not (_SO_PARAR.fullmatch(normalizar(x).strip(" .!")) or _PARAR.search(normalizar(x)))
    ]
    return len(resto) < len(linhas), "\n".join(resto).strip()


def guardar_escolha(agente: Agente, telefone: str, aceita: bool) -> None:
    agente.repo.salvar_convites(telefone, aceita, agente.relogio.agora().isoformat())
    agente.repo.registrar_auditoria("convites", {"cliente": telefone, "aceita": aceita})


def pergunta_apos_marcar(agente: Agente, t: Turno) -> str:
    """Uma única vez por cliente. Sem resposta, vale como não aceita."""
    if t.pelo_dono or t.msg.contato == agente.config.telefone_dono:
        return ""
    c = agente.repo.obter_cliente(t.cliente_tel) or {}
    if c.get("convites") is not None or c.get("convites_perguntado_em"):
        return ""
    agente.repo.marcar_convites_perguntado(t.cliente_tel, agente.relogio.agora().isoformat())
    return PERGUNTA


def abrir_convite(agente: Agente, conversa: Conversa) -> None:
    """A cliente escreveu depois de um convite: a resposta dela continua dali."""
    if conversa.estado != "livre" or conversa.acao:
        return
    desde = (agente.relogio.agora() - RESPOSTA).isoformat()
    abertos = [
        c
        for c in agente.repo.listar_registros(COLECAO, conversa.contato)
        if not c["respondido"] and c["em"] >= desde
    ]
    if not abertos:
        return
    convite = max(abertos, key=lambda c: c["em"])
    agente.repo.guardar_registro(COLECAO, convite["id"], {**convite, "respondido": True})
    conversa.acao, conversa.servico_id = "convite", convite["servicos"][0]


def responder(agente: Agente, t: Turno, i: Interpretacao) -> bool:
    """Trata a resposta à pergunta ou ao convite. False: a conversa segue o caminho normal."""
    c = t.conversa
    acao = c.acao
    if acao not in ("convites", "convite"):
        return False
    if i.intencao in ("saudacao", "agradecimento", "despedida"):
        return False
    c.acao = None  # mudou de assunto: não insiste
    if acao == "convites":
        if i.intencao not in ("confirmar", "negar"):
            return False
        aceita = i.intencao == "confirmar"
        guardar_escolha(agente, t.cliente_tel, aceita)
        t.dizer(
            "Combinado, eu te aviso! 😊 Para parar de receber, é só responder PARAR."
            if aceita
            else "Tudo bem, não vou enviar 😊"
        )
        return not (i.data or i.hora or i.servico)
    quer = i.intencao == "confirmar" or (
        i.intencao == "outro" and _QUERO.match(normalizar(t.msg.texto).strip())
    )
    if quer:
        agente._fluxo_marcar(t, i, acao="marcar")
        return True
    if i.intencao == "negar":
        c.servico_id, c.despediu = None, True
        t.dizer("Tudo bem, obrigado por avisar! Quando quiser, é só chamar 😊")
        return True
    return False


# ---------------------------------------------------------------- envio
def enviar_convites(agente: Agente, modelo: str) -> int:
    prazos = {s.id: s.retoque_dias for s in agente.config.servicos if s.retoque_dias}
    if not prazos:
        return 0
    from .avisos import avisar_cliente
    from .exclusao import FUTURO

    agora = agente.relogio.agora()
    enviados: dict[str, list[dict[str, Any]]] = {}
    hoje = 0
    for c in agente.repo.listar_registros(COLECAO):
        enviados.setdefault(c["cliente"], []).append(c)
        hoje += datetime.fromisoformat(c["em"]).date() == agora.date()

    desde = agora - timedelta(days=max(prazos.values()) + ATRASO_MAXIMO + 1)
    eventos: dict[str, list[Agendamento]] = {}
    for e in agente.cal.agendamentos_entre(desde, agora + FUTURO):
        if e.criado_pelo_agente and e.telefone:
            eventos.setdefault(e.telefone, []).append(e)

    feitos = falhas = 0
    for cliente in agente.repo.listar_clientes():
        if hoje + feitos >= MAX_POR_DIA or falhas >= MAX_FALHAS:
            break
        tel = cliente["telefone"]
        if cliente["convites"] is not True or tel == agente.config.telefone_dono:
            continue
        anteriores = enviados.get(tel, [])
        if any(agora - datetime.fromisoformat(c["em"]) < INTERVALO for c in anteriores):
            continue
        ja_convidados = {e for c in anteriores for e in c["eventos"]}
        no_prazo = _no_prazo(agente, eventos.get(tel, []), prazos, ja_convidados)
        if not no_prazo or agente._carregar_conversa(tel).estado != "livre":
            continue
        servicos = [e.servico_id for e in no_prazo]
        nomes = " e ".join(s.nome for i in servicos if (s := agente.config.servico(i)))
        convite = {
            "id": no_prazo[0].id_evento,
            "cliente": tel,
            "servicos": servicos,
            "eventos": [e.id_evento for e in no_prazo],
            "em": agora.isoformat(),
            "respondido": False,
            "marcou_em": None,
        }
        # Guardado antes: numa falha no meio, é melhor faltar um convite do que repetir.
        agente.repo.guardar_registro(COLECAO, convite["id"], convite)
        nome = (cliente["nome"] or "").split(" ")[0] or "cliente"
        try:
            avisar_cliente(
                agente,
                tel,
                f"Olá, {nome}! Está chegando a hora do retoque de {nomes}. Quer marcar um "
                "horário? Responda SIM que eu mostro os horários livres. Para não receber mais "
                "convites, responda PARAR.",
                modelo,
                [nome, nomes],
            )
        except Exception:  # noqa: BLE001
            log.exception("Falha ao enviar um convite de retoque")
            agente.repo.remover_registro(COLECAO, convite["id"])
            falhas += 1
            continue
        agente.repo.registrar_auditoria("convite_enviado", {"cliente": tel})
        feitos += 1
    return feitos


def _no_prazo(
    agente: Agente, eventos: list[Agendamento], prazos: dict[str, int], ja_convidados: set[str]
) -> list[Agendamento]:
    """O último atendimento de cada serviço que está na hora do retoque; o mais atrasado antes."""
    agora = agente.relogio.agora()
    if any(e.fim > agora for e in eventos):
        return []
    ultimos = {e.servico_id: e for e in eventos if e.status != "faltou"}  # já vêm em ordem
    achados = []
    for id_servico, e in ultimos.items():
        if id_servico not in prazos or e.id_evento in ja_convidados:
            continue
        prazo = e.inicio.astimezone(agente.config.tz).date() + timedelta(days=prazos[id_servico])
        faltam = (prazo - agora.date()).days
        if -ATRASO_MAXIMO <= faltam <= ANTECEDENCIA:
            achados.append((faltam, e))
    return [e for _, e in sorted(achados, key=lambda a: a[0])]


def registrar_marcacao(agente: Agente, telefone: str) -> None:
    """Liga o horário novo ao convite recente, para o dono ver o resultado no painel."""
    agora = agente.relogio.agora()
    desde = (agora - INTERVALO).isoformat()
    for c in agente.repo.listar_registros(COLECAO, telefone):
        if not c["marcou_em"] and c["em"] >= desde:
            novo = {**c, "marcou_em": agora.isoformat(), "respondido": True}
            agente.repo.guardar_registro(COLECAO, c["id"], novo)
