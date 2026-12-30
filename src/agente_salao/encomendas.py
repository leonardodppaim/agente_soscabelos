"""Módulo 017 — Produtos e encomendas: conversa, situação e resumo para o dono."""

from __future__ import annotations

import re
import uuid
from typing import TYPE_CHECKING, Any

from .agente.interpretador import LISTA_PRODUTOS
from .agente.textos import normalizar, reais

if TYPE_CHECKING:
    from .agente.agente import Agente, Turno
    from .dominio import Conversa, Interpretacao, Produto

COLECAO = "encomendas"
ABERTAS = ("nova", "comprada", "chegou")
ACOES = ("encomendar", "cancelar_encomenda", "produto")
MAX_QUANTIDADE = 20  # acima disso, quem combina é o dono
MAX_LISTA = 10
HORA_RESUMO = 18

SITUACAO = {
    "nova": "está anotada e entra na próxima compra do salão",
    "comprada": "já foi comprada pelo salão e ainda não chegou",
    "chegou": "já chegou! É só passar no salão para retirar",
}
_NUMERO = re.compile(r"(?:opcao |numero |o |a )?(\d{1,2})[ .!)]*")
_QUERO = re.compile(r"(quero|queria|claro|bora|com certeza|gostaria|aceito|vou querer)\b")


def nome_completo(p: Produto) -> str:
    detalhe = ", ".join(x for x in (p.linha, p.tamanho) if x)
    return f"{p.nome} ({detalhe})" if detalhe else p.nome


def abertas(agente: Agente, telefone: str = "") -> list[dict[str, Any]]:
    todas = agente.repo.listar_registros(COLECAO, telefone)
    return sorted((e for e in todas if e["situacao"] in ABERTAS), key=lambda e: e["em"])


def descrever(e: dict[str, Any]) -> str:
    return f"{e['quantidade']} × {e['produto']}"


def nova(
    agente: Agente, telefone: str, nome: str, p: Produto, quantidade: int, id_encomenda: str = ""
) -> dict[str, Any]:
    agora = agente.relogio.agora().isoformat()
    encomenda = {
        "id": id_encomenda or uuid.uuid4().hex,
        "cliente": telefone,
        "nome": nome,
        "produto_id": p.id,
        "produto": nome_completo(p),
        "preco": p.preco,  # o preço daquele momento: mudar o cadastro não muda a encomenda
        "quantidade": quantidade,
        "situacao": "nova",
        "em": agora,
        "mexida_em": agora,
        "no_resumo": False,
        "avisada": None,
        "paga": False,
        "forma": None,
    }
    agente.repo.guardar_registro(COLECAO, encomenda["id"], encomenda)
    return encomenda


# ---------------------------------------------------------------- conversa
def pendencia(c: Conversa) -> str:
    if c.estado == "escolhendo_produto":
        return "Para continuar, responda com o número da lista."
    if c.estado == "confirmando" and c.acao == "encomendar":
        return "Sua encomenda ainda não está confirmada: responda SIM para eu registrar."
    if c.estado == "confirmando" and c.acao == "cancelar_encomenda":
        return "O cancelamento da encomenda ainda não está confirmado: responda SIM para cancelar."
    return ""


def _chamar_dono(agente: Agente, t: Turno, texto: str, motivo: str) -> None:
    if t.pelo_dono:
        t.dizer("Isso é com você. Use o painel para resolver.")
        return
    t.dizer(f"{texto} Vou chamar o responsável do salão, e ele te responde por aqui em breve.")
    agente.passar_para_humano(t.conversa, motivo, t.cliente_nome, detalhe=t.resumo)


def _escolher(t: Turno, acao: str, titulo: str, itens: list[tuple[str, str]], fim: str) -> None:
    c = t.conversa
    itens = itens[:MAX_LISTA]
    c.estado, c.acao, c.itens, c.falhas = "escolhendo_produto", acao, [i for i, _ in itens], 0
    linhas = "\n".join(f"{n}) {texto}" for n, (_, texto) in enumerate(itens, 1))
    t.dizer(f"{titulo}\n{linhas}\n{fim}")


def _confirmar(agente: Agente, t: Turno, produto: Produto, quantidade: int) -> None:
    c = t.conversa
    if quantidade > MAX_QUANTIDADE:
        _chamar_dono(agente, t, "É uma quantidade grande!", "encomenda de quantidade grande")
        return
    c.estado, c.acao, c.itens, c.falhas = "confirmando", "encomendar", [], 0
    c.produto_id, c.quantidade, c.preco_mostrado = produto.id, max(1, quantidade), produto.preco
    total = reais(produto.preco * c.quantidade)
    t.dizer(
        f"Posso encomendar {c.quantidade} × {nome_completo(produto)}? Total: {total}, "
        "com pagamento na retirada. Responda SIM para confirmar."
    )


def _pedir_cancelamento(agente: Agente, t: Turno, encomenda: dict[str, Any]) -> None:
    c = t.conversa
    if encomenda["situacao"] != "nova":
        c.reiniciar()
        _chamar_dono(
            agente,
            t,
            "Essa encomenda já foi comprada pelo salão.",
            f"a cliente quer cancelar uma encomenda já comprada: {descrever(encomenda)}",
        )
        return
    c.estado, c.acao, c.itens = "confirmando", "cancelar_encomenda", [encomenda["id"]]
    t.dizer(f"Quer mesmo cancelar a encomenda de {descrever(encomenda)}? Responda SIM.")


def responder(agente: Agente, t: Turno, i: Interpretacao) -> bool:
    """Continua uma encomenda em andamento. False: a conversa segue o caminho normal."""
    c = t.conversa
    if c.acao not in ACOES:
        return False
    texto = normalizar(t.msg.texto).strip()
    m = _NUMERO.fullmatch(texto)
    numero = int(m[1]) if m else None
    simples = i.intencao in ("outro", "confirmar", "escolher_opcao") and not (i.data or i.hora)

    if c.acao == "produto":  # acabou de ver um produto: "quero", "sim", "2"
        produto = agente.config.produto(c.produto_id or "")
        quer = (
            (simples and (i.intencao == "confirmar" or numero or i.quantidade))
            or (i.intencao == "outro" and _QUERO.match(texto))
            or (i.intencao == "encomendar" and not i.produtos and not i.pergunta)
        )
        c.acao = c.produto_id = None
        if quer and produto and produto.ativo:
            _confirmar(agente, t, produto, i.quantidade or numero or 1)
            return True
        return False

    if i.intencao in ("negar", "cancelar", "cancelar_encomenda"):
        cancelando = c.acao == "cancelar_encomenda"
        if cancelando and i.intencao != "negar" and c.estado == "confirmando":
            _cancelar_agora(agente, t)
            return True
        c.reiniciar()
        t.dizer(
            "Tudo bem, a encomenda continua anotada 😊"
            if cancelando
            else "Tudo bem, não registrei nada. Se quiser outro produto, é só chamar 😊"
        )
        return True

    if c.estado == "escolhendo_produto":
        dos_itens = [p for p in i.produtos if p in c.itens]
        escolhido = None
        if numero and 1 <= numero <= len(c.itens):
            escolhido = c.itens[numero - 1]
        elif len(dos_itens) == 1:
            escolhido = dos_itens[0]
        if escolhido and c.acao == "cancelar_encomenda":
            _pedir_cancelamento(agente, t, agente.repo.obter_registro(COLECAO, escolhido))
            return True
        if escolhido and (produto := agente.config.produto(escolhido)):
            pedida = i.quantidade if not numero else None
            _confirmar(agente, t, produto, pedida or c.quantidade or 1)
            return True
        if simples:
            c.falhas += 1
            if c.falhas >= 2:
                _chamar_dono(agente, t, "Não consegui entender.", "dúvida em uma encomenda")
            else:
                t.dizer("Não entendi qual. Responda com o número da lista, por favor.")
            return True
        if i.intencao in ("marcar", "remarcar"):
            c.reiniciar()
        return False

    if c.acao == "cancelar_encomenda":
        if i.intencao == "confirmar":
            _cancelar_agora(agente, t)
            return True
        return False

    # confirmando uma encomenda
    produto = agente.config.produto(c.produto_id or "")
    quantidade = i.quantidade or numero
    mesma = not i.produtos or i.produtos == [c.produto_id]
    if quantidade and quantidade != c.quantidade and mesma and produto:
        if simples or i.intencao == "encomendar":
            _confirmar(agente, t, produto, quantidade)
            return True
    if i.intencao == "confirmar":
        _registrar(agente, t, produto)
        return True
    if i.intencao in ("marcar", "remarcar"):
        c.reiniciar()
        t.dizer("Deixei a encomenda de lado por enquanto; se ainda quiser, é só pedir de novo.")
    return False


def _registrar(agente: Agente, t: Turno, produto: Produto | None) -> None:
    c = t.conversa
    if not produto or not produto.ativo:
        c.reiniciar()
        t.dizer("Esse produto não está mais disponível. Quer ver outro?")
        return
    if produto.preco != c.preco_mostrado:
        t.dizer("O preço desse produto acabou de mudar.")
        _confirmar(agente, t, produto, c.quantidade or 1)
        return
    # O id vem da mensagem: refazer uma tentativa interrompida não duplica a encomenda.
    id_encomenda = uuid.uuid5(uuid.NAMESPACE_URL, f"encomenda:{t.msg.id}").hex
    e = agente.repo.obter_registro(COLECAO, id_encomenda) or nova(
        agente, t.cliente_tel, t.cliente_nome, produto, c.quantidade or 1, id_encomenda
    )
    agente.repo.registrar_auditoria(
        "encomendou", {"cliente": t.cliente_tel, "encomenda": e["id"], "pelo_dono": t.pelo_dono}
    )
    t.dizer(
        f"Prontinho! ✅ Encomenda registrada: {descrever(e)}, "
        f"{reais(e['preco'] * e['quantidade'])}. Eu te aviso por aqui quando chegar. "
        "O pagamento é na retirada."
    )
    c.reiniciar()


def _cancelar_agora(agente: Agente, t: Turno) -> None:
    e = agente.repo.obter_registro(COLECAO, t.conversa.itens[0])
    if e and e["situacao"] in ("comprada", "chegou"):
        _pedir_cancelamento(agente, t, e)  # o dono comprou enquanto ela respondia
        return
    if e and e["situacao"] == "nova":
        mudar(agente, e, "cancelada")
        agente.repo.registrar_auditoria(
            "cancelou_encomenda", {"cliente": t.cliente_tel, "encomenda": e["id"]}
        )
    t.conversa.reiniciar()
    t.dizer("Pronto, cancelei a encomenda. Se precisar de algo, é só chamar 😊")


def mudar(agente: Agente, e: dict[str, Any], situacao: str, **dados: Any) -> None:
    agora = agente.relogio.agora().isoformat()
    e.update(situacao=situacao, mexida_em=agora, **{f"{situacao}_em": agora}, **dados)
    agente.repo.guardar_registro(COLECAO, e["id"], e)


def atender(agente: Agente, t: Turno, i: Interpretacao) -> bool:
    """Intenções sobre produtos. False quando a mensagem é de outro assunto."""
    if i.intencao == "consultar_encomenda":
        _consultar(agente, t)
    elif i.intencao == "cancelar_encomenda":
        _cancelar(agente, t)
    elif i.intencao in ("encomendar", "duvida_produto"):
        _pedir_ou_explicar(agente, t, i)
    else:
        return False
    return True


def _pedir_ou_explicar(agente: Agente, t: Turno, i: Interpretacao) -> None:
    c = t.conversa
    c.falhas = 0
    ativos = [p for p in agente.config.produtos if p.ativo]
    achados = [p for p in ativos if p.id in i.produtos]
    if i.pergunta == LISTA_PRODUTOS and not achados:
        achados = ativos
    if not achados:
        _chamar_dono(
            agente,
            t,
            "Esse produto eu não tenho aqui na minha lista.",
            "a cliente quer um produto que não está no cadastro",
        )
        return
    pendente = agente._pendencia(c) if c.acao not in ACOES else ""
    explicar = i.intencao == "duvida_produto"
    if pendente and not explicar:
        t.dizer(f"Já te ajudo com o produto! Antes, vamos terminar o que começamos. {pendente}")
        return
    if len(achados) > 1:
        itens = [(p.id, f"{nome_completo(p)}: {reais(p.preco)}") for p in achados]
        if pendente:
            t.dizer("\n".join(f"- {texto}" for _, texto in itens[:MAX_LISTA]) + f"\n{pendente}")
            return
        c.quantidade = i.quantidade
        titulo = "Temos estes produtos:" if explicar else "Qual destes você quer?"
        _escolher(t, "encomendar", titulo, itens, "Para encomendar, responda com o número.")
        return
    [produto] = achados
    if not explicar:
        _confirmar(agente, t, produto, i.quantidade or 1)
        return
    ficha = f"{nome_completo(produto)}" + (f": {produto.descricao}" if produto.descricao else "")
    ficha += f"\nValor: {reais(produto.preco)}"
    if pendente:
        t.dizer(f"{ficha}\n{pendente}")
        return
    c.reiniciar()
    c.acao, c.produto_id = "produto", produto.id
    t.dizer(f"{ficha}\nQuer encomendar? É só me dizer quantos.")


def _consultar(agente: Agente, t: Turno) -> None:
    lista = abertas(agente, t.cliente_tel)
    t.conversa.falhas = 0
    if not lista:
        t.dizer("Não encontrei encomenda em andamento no seu nome. Quer encomendar algum produto?")
        return
    t.dizer("\n".join(f"{descrever(e)}: {SITUACAO[e['situacao']]}." for e in lista))
    if p := agente._pendencia(t.conversa):
        t.dizer(p)


def _cancelar(agente: Agente, t: Turno) -> None:
    lista = abertas(agente, t.cliente_tel)
    if not lista:
        t.dizer("Não encontrei encomenda em andamento no seu nome.")
    elif len(lista) == 1:
        _pedir_cancelamento(agente, t, lista[0])
    else:
        itens = [(e["id"], descrever(e)) for e in lista]
        _escolher(
            t, "cancelar_encomenda", "Qual encomenda você quer cancelar?", itens, "Diga o número."
        )


# ---------------------------------------------------------------- resumo do dia
def enviar_resumo(agente: Agente) -> int:
    """Às 18h, e só quando há encomenda nova desde o último resumo."""
    if agente.relogio.agora().hour < HORA_RESUMO or not agente.config.telefone_dono:
        return 0
    novas = [e for e in abertas(agente) if e["situacao"] == "nova" and not e["no_resumo"]]
    if not novas:
        return 0
    somas: dict[str, int] = {}
    for e in novas:
        somas[e["produto"]] = somas.get(e["produto"], 0) + e["quantidade"]
    itens = [f"{n} × {produto}" for produto, n in somas.items()]
    titulo = "1 encomenda nova" if len(novas) == 1 else f"{len(novas)} encomendas novas"
    agente._avisar_dono(
        f"{titulo}:\n" + "\n".join(f"- {x}" for x in itens) + "\nVeja a lista no #painel.",
        "Encomendas do dia",
        "-",
        f"{titulo}: {'; '.join(itens)}",
    )
    for e in novas:
        agente.repo.guardar_registro(COLECAO, e["id"], {**e, "no_resumo": True})
    return len(novas)
