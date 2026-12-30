"""Painel: catálogo de produtos, lista de compras, chegadas e entregas (spec 017)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from pydantic import Field

from .. import encomendas
from ..agente.textos import normalizar
from ..avisos import avisar_cliente
from ..dominio import Produto
from .base import ErroPainel, Texto, novo_id, telefone_valido
from .vendas import Forma

if TYPE_CHECKING:
    from .servico import Painel

log = logging.getLogger(__name__)


class DadosProduto(Texto):
    nome: str = Field(min_length=1, max_length=60)
    linha: str = Field(default="", max_length=60)
    tamanho: str = Field(default="", max_length=30)
    preco: float = Field(gt=0, le=100000)
    descricao: str = Field(default="", max_length=500)
    ativo: bool = True


class DadosEncomenda(Texto):
    telefone: str = Field(max_length=30)
    nome: str = Field(min_length=1, max_length=80)
    produto_id: str
    quantidade: int = Field(ge=1, le=100)


class DadosChegada(Texto):
    produto_id: str
    quantidade: int = Field(ge=1, le=1000)


class DadosEntrega(Texto):
    forma: Forma | None = None  # vazio: entregue sem registrar pagamento


class Produtos:
    def __init__(self, painel: Painel, modelo_chegada: str) -> None:
        self.p, self.repo, self.modelo = painel, painel.agente.repo, modelo_chegada

    # ------------------------------------------------------------------ catálogo
    def salvar(self, id_produto: str | None, dados: DadosProduto) -> str:
        lista = list(self.p.config.produtos)
        novo = Produto(id=id_produto or "novo", **dados.model_dump())
        chave = normalizar(encomendas.nome_completo(novo))
        if any(
            normalizar(encomendas.nome_completo(x)) == chave for x in lista if x.id != id_produto
        ):
            raise ErroPainel("Já existe um produto com esse nome, linha e tamanho.", 409)
        ids = {x.id for x in lista}
        if id_produto is None:
            id_produto = novo_id(f"{dados.nome} {dados.tamanho}", ids)
            lista.append(novo.model_copy(update={"id": id_produto}))
        elif id_produto in ids:
            lista = [novo if x.id == id_produto else x for x in lista]
        else:
            raise ErroPainel("Produto não encontrado.", 404)
        self.p._salvar_config(
            "salvou_produto",
            f"{id_produto}: {dados.preco}, {'ativo' if dados.ativo else 'fora de linha'}",
            produtos=lista,
        )
        return id_produto

    # ------------------------------------------------------------------ encomendas
    def listar(self) -> dict[str, Any]:
        abertas = encomendas.abertas(self.p.agente)
        nomes = {c["telefone"]: c["nome"] for c in self.repo.listar_clientes()}
        for e in abertas:
            e["nome"] = nomes.get(e["cliente"]) or e["nome"]
        return {
            "compras": self._somar(abertas, "nova"),
            "a_chegar": self._somar(abertas, "comprada"),
            "encomendas": abertas,
        }

    @staticmethod
    def _somar(lista: list[dict[str, Any]], situacao: str) -> list[dict[str, Any]]:
        grupos: dict[str, dict[str, Any]] = {}
        for e in lista:
            if e["situacao"] == situacao:
                g = grupos.setdefault(
                    e["produto_id"],
                    {"produto_id": e["produto_id"], "produto": e["produto"], "ids": []},
                )
                g["quantidade"] = g.get("quantidade", 0) + e["quantidade"]
                g["ids"].append(e["id"])
        return sorted(grupos.values(), key=lambda g: normalizar(g["produto"]))

    def encomendar(self, dados: DadosEncomenda) -> dict[str, Any]:
        tel = telefone_valido(dados.telefone)
        produto = self.p.config.produto(dados.produto_id)
        if not produto or not produto.ativo:
            raise ErroPainel("Esse produto não está mais no cadastro.")
        if self.repo.obter_nome_cliente(tel) != dados.nome:
            self.repo.salvar_nome_cliente(tel, dados.nome)
        e = encomendas.nova(self.p.agente, tel, dados.nome, produto, dados.quantidade)
        self.p._registrar("encomendou", cliente=tel, encomenda=e["id"])
        return e

    def _obter(self, id_encomenda: str) -> dict[str, Any]:
        e = self.repo.obter_registro(encomendas.COLECAO, id_encomenda)
        if not e or e["situacao"] not in encomendas.ABERTAS:
            raise ErroPainel("Essa encomenda não está mais em andamento.", 404)
        return e

    def comprar(self, ids: list[str]) -> int:
        """Só as que o dono viu na lista: as que chegaram depois entram na próxima."""
        n = 0
        for i in ids:
            e = self.repo.obter_registro(encomendas.COLECAO, i)
            if e and e["situacao"] == "nova":
                encomendas.mudar(self.p.agente, e, "comprada")
                n += 1
        self.p._registrar("comprou", quantidade=n)
        return n

    def chegou(self, dados: DadosChegada) -> dict[str, Any]:
        """Avisa por ordem de pedido, enquanto a quantidade der."""
        fila = [
            e
            for e in encomendas.abertas(self.p.agente)
            if e["situacao"] == "comprada" and e["produto_id"] == dados.produto_id
        ]
        if not fila:
            raise ErroPainel("Não há encomenda comprada desse produto.", 404)
        sobra, avisadas, falhas = dados.quantidade, 0, []
        for e in fila:
            if e["quantidade"] > sobra:
                break
            sobra -= e["quantidade"]
            encomendas.mudar(self.p.agente, e, "chegou", avisada=False)
            if self._avisar(e):
                encomendas.mudar(self.p.agente, e, "chegou", avisada=True)
                avisadas += 1
            else:
                falhas.append(e["nome"])
        esperando = len(fila) - avisadas - len(falhas)
        self.p._registrar("chegou", item=dados.produto_id, quantidade=dados.quantidade)
        return {"avisadas": avisadas, "falhas": falhas, "sobra": sobra, "esperando": esperando}

    def _avisar(self, e: dict[str, Any]) -> bool:
        nome = (self.repo.obter_nome_cliente(e["cliente"]) or e["nome"] or "cliente").split(" ")[0]
        item = encomendas.descrever(e)
        try:
            avisar_cliente(
                self.p.agente,
                e["cliente"],
                f"Olá, {nome}! Boa notícia: sua encomenda chegou 🎉 Produto: {item}. É só passar "
                "no salão para retirar. Se precisar de algo, é só responder por aqui.",
                self.modelo,
                [nome, item],
            )
        except Exception:  # noqa: BLE001 - o painel mostra quem não foi avisada
            log.exception("Falha ao avisar que a encomenda chegou")
            return False
        return True

    def entregar(self, id_encomenda: str, forma: Forma | None) -> None:
        e = self._obter(id_encomenda)
        if e["situacao"] != "chegou":
            raise ErroPainel("Marque primeiro que o produto chegou.")
        encomendas.mudar(self.p.agente, e, "entregue", paga=bool(forma), forma=forma)
        self.p._registrar("entregou", cliente=e["cliente"], encomenda=e["id"], forma=forma)

    def cancelar(self, id_encomenda: str) -> None:
        e = self._obter(id_encomenda)
        encomendas.mudar(self.p.agente, e, "cancelada")
        self.p._registrar("cancelou_encomenda", cliente=e["cliente"], encomenda=e["id"])
