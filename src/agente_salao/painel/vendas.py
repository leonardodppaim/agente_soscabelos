"""Painel: pacotes, vendas, sessões e parcelas (spec 016)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field

from .. import pacotes
from ..dominio import Pacote
from .base import ErroPainel, Texto, novo_id

if TYPE_CHECKING:
    from .servico import Painel


class DadosPacote(Texto):
    nome: str = Field(min_length=1, max_length=60)
    servico_id: str
    sessoes: int = Field(ge=1, le=100)
    preco: float = Field(gt=0, le=100000)


class DadosParcela(Texto):
    valor: float = Field(gt=0, le=100000)
    vence: date


class DadosVenda(Texto):
    cliente: str
    pacote_id: str
    parcelas: list[DadosParcela] = Field(min_length=1, max_length=24)


class DadosCobranca(Texto):
    chave_pix: str = Field(default="", max_length=100)
    lembrete_parcela: bool = False
    dias_lembrete_parcela: int = Field(default=3, ge=1, le=15)


Forma = Literal["pix", "dinheiro", "cartao"]


def _centavos(valor: float) -> int:
    return round(valor * 100)


class Vendas:
    def __init__(self, painel: Painel) -> None:
        self.p, self.repo = painel, painel.agente.repo

    # ------------------------------------------------------------------ cadastro
    def salvar_pacote(self, id_pacote: str | None, dados: DadosPacote) -> str:
        self.p._servico(dados.servico_id)
        lista = list(self.p.config.pacotes)
        ids = {x.id for x in lista}
        if id_pacote is None:
            id_pacote = novo_id(dados.nome, ids)
            lista.append(Pacote(id=id_pacote, **dados.model_dump()))
        elif id_pacote in ids:
            novo = Pacote(id=id_pacote, **dados.model_dump())
            lista = [novo if x.id == id_pacote else x for x in lista]
        else:
            raise ErroPainel("Pacote não encontrado.", 404)
        self.p._salvar_config("salvou_pacote", f"{id_pacote}: {dados.preco}", pacotes=lista)
        return id_pacote

    def tirar_pacote(self, id_pacote: str) -> None:
        """As vendas já feitas guardam uma cópia e não mudam."""
        lista = [x for x in self.p.config.pacotes if x.id != id_pacote]
        self.p._salvar_config("tirou_pacote", id_pacote, pacotes=lista)

    def salvar_cobranca(self, dados: DadosCobranca) -> None:
        if dados.lembrete_parcela and not dados.chave_pix:
            raise ErroPainel("Informe a chave Pix antes de ligar os lembretes.")
        self.p._salvar_config(
            "salvou_cobranca",
            f"lembrete: {dados.lembrete_parcela}, {dados.dias_lembrete_parcela} dias",
            **dados.model_dump(),
        )

    # ------------------------------------------------------------------ vendas
    def listar(self) -> list[dict[str, Any]]:
        nomes = {c["telefone"]: c["nome"] for c in self.repo.listar_clientes()}
        return [self.ver(v, nomes.get(v["cliente"]) or "") for v in pacotes.ativas(self.p.agente)]

    def ver(self, venda: dict[str, Any], nome: str) -> dict[str, Any]:
        hoje = self.p._agora().date().isoformat()
        parcelas = [
            {**x, "vencida": not x["paga_em"] and x["vence"] < hoje} for x in venda["parcelas"]
        ]
        return {**venda, "nome": nome, "restam": pacotes.restantes(venda), "parcelas": parcelas}

    def vender(self, dados: DadosVenda) -> dict[str, Any]:
        cliente = self.repo.obter_cliente(dados.cliente)
        if not cliente:
            raise ErroPainel("Cliente não encontrada.", 404)
        pacote = next((x for x in self.p.config.pacotes if x.id == dados.pacote_id), None)
        if not pacote:
            raise ErroPainel("Esse pacote não está mais no cadastro.")
        soma, total = sum(_centavos(x.valor) for x in dados.parcelas), _centavos(pacote.preco)
        if soma != total:
            raise ErroPainel(
                f"As parcelas somam {pacotes.reais(soma / 100)}, mas o pacote custa "
                f"{pacotes.reais(pacote.preco)}."
            )
        venda = {
            "id": uuid.uuid4().hex,
            "cliente": dados.cliente,
            "pacote": pacote.nome,
            "servico_id": pacote.servico_id,
            "sessoes": pacote.sessoes,
            "total": pacote.preco,
            "em": self.p._agora().isoformat(),
            "usadas": [],
            "parcelas": [
                {
                    "valor": round(x.valor, 2),
                    "vence": x.vence.isoformat(),
                    "paga_em": None,
                    "forma": None,
                    "lembrada_em": None,
                }
                for x in sorted(dados.parcelas, key=lambda x: x.vence)
            ],
        }
        self._guardar(venda, "vendeu_pacote")
        return self.ver(venda, cliente["nome"])

    def apagar(self, id_venda: str) -> None:
        """Só para venda registrada por engano: sem sessão usada nem parcela paga."""
        venda = self.repo.obter_registro(pacotes.COLECAO, id_venda)
        if not venda:
            raise ErroPainel("Venda não encontrada.", 404)
        if venda["usadas"] or any(x["paga_em"] for x in venda["parcelas"]):
            raise ErroPainel(
                "Essa venda já tem sessão usada ou parcela paga. Desfaça isso antes de apagar.", 409
            )
        self.repo.remover_registro(pacotes.COLECAO, id_venda)
        self.p._registrar("apagou_venda", cliente=venda["cliente"], venda=id_venda)

    def _guardar(self, venda: dict[str, Any], acao: str, **dados: Any) -> None:
        venda["mexida_em"] = self.p._agora().isoformat()
        self.repo.guardar_registro(pacotes.COLECAO, venda["id"], venda)
        self.p._registrar(acao, cliente=venda["cliente"], venda=venda["id"], **dados)

    # ------------------------------------------------------------------ sessões
    def situacao(self, evento: dict[str, Any], vendas: list[dict[str, Any]]) -> str:
        """Do evento em relação aos pacotes da cliente: descontada, disponivel, esgotado ou ""."""
        dela = [v for v in vendas if v["cliente"] == evento["telefone"]]
        if any(u["evento"] == evento["id"] for v in dela for u in v["usadas"]):
            return "descontada"
        do_servico = [v for v in dela if v["servico_id"] == evento["servico"]]
        if any(pacotes.restantes(v) for v in do_servico):
            return "disponivel"
        return "esgotado" if do_servico else ""

    def descontar(self, id_evento: str) -> int:
        ag = self.p._ler_agenda(lambda: self.p.agente.cal.obter(id_evento))
        evento = self.p._evento(ag) if ag else None
        if not evento or not evento["passado"]:
            raise ErroPainel("Só dá para descontar um horário que já passou.")
        vendas = sorted(
            self.repo.listar_registros(pacotes.COLECAO, ag.telefone), key=lambda v: v["em"]
        )
        situacao = self.situacao(evento, vendas)
        if situacao == "descontada":
            raise ErroPainel("Esse horário já foi descontado.", 409)
        if situacao == "esgotado":
            raise ErroPainel("O pacote dela não tem mais sessões.", 409)
        if not situacao:
            raise ErroPainel("Ela não tem pacote deste serviço.", 409)
        venda = next(v for v in vendas if v["servico_id"] == ag.servico_id and pacotes.restantes(v))
        venda["usadas"].append({"evento": id_evento, "em": self.p._agora().isoformat()})
        self._guardar(venda, "descontou_sessao", evento=id_evento)
        return pacotes.restantes(venda)

    def desfazer_desconto(self, id_evento: str) -> int:
        for venda in self.repo.listar_registros(pacotes.COLECAO):
            restantes = [u for u in venda["usadas"] if u["evento"] != id_evento]
            if len(restantes) < len(venda["usadas"]):
                venda["usadas"] = restantes
                self._guardar(venda, "desfez_sessao", evento=id_evento)
                return pacotes.restantes(venda)
        raise ErroPainel("Esse horário não foi descontado.", 404)

    # ------------------------------------------------------------------ parcelas
    def pagar(self, id_venda: str, numero: int, forma: Forma | None) -> dict[str, Any]:
        """Sem forma, desfaz o pagamento."""
        venda = self.repo.obter_registro(pacotes.COLECAO, id_venda)
        if not venda or not 0 <= numero < len(venda["parcelas"]):
            raise ErroPainel("Parcela não encontrada.", 404)
        parcela = venda["parcelas"][numero]
        parcela["paga_em"] = self.p._agora().isoformat() if forma else None
        parcela["forma"] = forma
        self._guardar(venda, "pagamento" if forma else "desfez_pagamento", parcela=numero)
        nome = self.repo.obter_nome_cliente(venda["cliente"]) or ""
        return self.ver(venda, nome)
