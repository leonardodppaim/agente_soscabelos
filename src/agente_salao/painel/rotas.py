"""Rotas do painel. Tudo em /painel/api exige sessão, menos a entrada."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import date, datetime
from importlib import resources
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from ..dominio import Faixa
from .acesso import VALIDADE_SESSAO, entrar, sessao_valida
from .base import ErroPainel
from .produtos import DadosChegada, DadosEncomenda, DadosEntrega, DadosProduto
from .servico import (
    DadosCliente,
    DadosMarcacao,
    DadosPergunta,
    DadosServico,
    Painel,
)
from .vendas import DadosCobranca, DadosPacote, DadosVenda, Forma

if TYPE_CHECKING:
    from ..app import Dependencias

COOKIE = "painel"
CAMPOS = {
    "nome": "o nome",
    "telefone": "o telefone",
    "duracao_min": "a duração (de 5 a 600 minutos)",
    "preco": "o preço",
    "max_simultaneos": "clientes ao mesmo tempo (de 1 a 10)",
    "retoque_dias": "o prazo do retoque (de 10 a 365 dias)",
    "sessoes": "o número de sessões (de 1 a 100)",
    "valor": "o valor das parcelas",
    "vence": "o vencimento das parcelas",
    "dias_lembrete_parcela": "os dias de antecedência (de 1 a 15)",
    "quantidade": "a quantidade",
    "descricao": "a descrição (até 500 letras)",
    "observacoes": "as observações (até 500 letras)",
    "tema": "o assunto",
    "resposta": "a resposta (até 1000 letras)",
    "palavras": "as palavras-chave",
    "inicio": "o horário de início",
    "fim": "o horário de fim (precisa ser depois do início)",
}


class PedidoEntrada(BaseModel):
    codigo: str


class PedidoRemarcar(BaseModel):
    inicio: datetime
    avisar: bool


class PedidoFalta(BaseModel):
    faltou: bool


class PedidoPagamento(BaseModel):
    forma: Forma | None = None


class PedidoCompra(BaseModel):
    ids: list[str]


class PedidoNovaCliente(DadosCliente):
    telefone: str


def _seguranca(resposta: Response, politica: str = "default-src 'none'") -> None:
    resposta.headers["Cache-Control"] = "no-store"
    resposta.headers["Referrer-Policy"] = "no-referrer"
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["Content-Security-Policy"] = (
        f"{politica}; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )


def registrar(app: FastAPI, deps: Callable[[], Dependencias]) -> None:
    def do_painel(response: Response, x_painel: str | None = Header(default=None)) -> None:
        # Um site de fora não consegue mandar este cabeçalho: evita pedidos forjados.
        if x_painel != "1":
            raise HTTPException(status_code=403, detail="pedido inválido")
        _seguranca(response)

    def autenticado(painel: str | None = Cookie(default=None)) -> None:
        if not sessao_valida(deps().agente, painel):
            raise HTTPException(status_code=401, detail="Entre de novo no painel.")

    def obter() -> Painel:
        d = deps()
        return Painel(
            d.agente, d.cfg.whatsapp_modelo_aviso_cliente, d.cfg.whatsapp_modelo_encomenda
        )

    def mudar(acao: Callable[[Painel], Any]) -> Any:
        """Uma mudança por vez, sem cruzar com as respostas do agente em andamento."""
        with deps().atendente.trava:
            return acao(obter())

    @app.exception_handler(ErroPainel)
    async def erro_painel(_: Request, e: ErroPainel) -> JSONResponse:
        return JSONResponse({"detail": str(e)}, status_code=e.codigo)

    @app.exception_handler(RequestValidationError)
    async def erro_validacao(req: Request, e: RequestValidationError) -> Response:
        if not req.url.path.startswith("/painel/"):
            return await request_validation_exception_handler(req, e)
        nomes = [str(p) for erro in e.errors() for p in erro["loc"]]
        campos = list(dict.fromkeys(CAMPOS[n] for n in nomes if n in CAMPOS))
        texto = f"Confira {', '.join(campos)}." if campos else "Confira os dados preenchidos."
        return JSONResponse(jsonable_encoder({"detail": texto}), status_code=422)

    @app.get("/painel", response_class=HTMLResponse, include_in_schema=False)
    def pagina() -> HTMLResponse:
        nonce = secrets.token_urlsafe(16)
        html = resources.files("agente_salao").joinpath("estatico/painel.html").read_text("utf-8")
        resposta = HTMLResponse(html.replace("__NONCE__", nonce))
        _seguranca(
            resposta,
            f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
            "connect-src 'self'; img-src data:",
        )
        return resposta

    publico = APIRouter(prefix="/painel/api", dependencies=[Depends(do_painel)])
    api = APIRouter(prefix="/painel/api", dependencies=[Depends(do_painel), Depends(autenticado)])

    @publico.post("/entrar")
    def abrir(pedido: PedidoEntrada, response: Response) -> dict[str, bool]:
        sessao = entrar(deps().agente, pedido.codigo)
        if not sessao:
            raise HTTPException(status_code=401, detail="Esse link venceu ou já foi usado.")
        response.set_cookie(
            COOKIE,
            sessao,
            max_age=int(VALIDADE_SESSAO.total_seconds()),
            path="/painel",
            secure=True,
            httponly=True,
            samesite="strict",
        )
        return {"ok": True}

    @api.post("/sair-de-todos")
    def sair(response: Response) -> dict[str, bool]:
        deps().repo.apagar_acessos()
        response.delete_cookie(COOKIE, path="/painel")
        return {"ok": True}

    @api.get("/salao")
    def salao() -> dict[str, Any]:
        p = obter()
        return {**p.salao(), "hoje": deps().agente.relogio.agora().date().isoformat()}

    # agenda
    @api.get("/agenda")
    def agenda(dia: date) -> list[dict[str, Any]]:
        return obter().agenda(dia)

    @api.get("/livres")
    def livres(servico: str, dia: date, ignorar: str = "") -> list[str]:
        return obter().livres(servico, dia, ignorar)

    @api.post("/agendamentos")
    def marcar(dados: DadosMarcacao) -> dict[str, Any]:
        return mudar(lambda p: p.marcar(dados))

    @api.put("/agendamentos/{id_evento}")
    def remarcar(id_evento: str, pedido: PedidoRemarcar) -> dict[str, Any]:
        return mudar(lambda p: p.remarcar(id_evento, pedido.inicio, pedido.avisar))

    @api.delete("/agendamentos/{id_evento}")
    def cancelar(id_evento: str, avisar: bool) -> dict[str, Any]:
        return mudar(lambda p: p.cancelar(id_evento, avisar))

    @api.put("/agendamentos/{id_evento}/falta")
    def falta(id_evento: str, pedido: PedidoFalta) -> dict[str, bool]:
        mudar(lambda p: p.marcar_falta(id_evento, pedido.faltou))
        return {"ok": True}

    @api.get("/convites")
    def convites() -> list[dict[str, Any]]:
        return obter().convites()

    # clientes
    @api.get("/clientes")
    def clientes(busca: str = "") -> list[dict[str, Any]]:
        return obter().clientes(busca)

    @api.post("/clientes")
    def nova_cliente(dados: PedidoNovaCliente) -> dict[str, Any]:
        return mudar(lambda p: p.salvar_cliente(dados.telefone, _so_cliente(dados), nova=True))

    @api.get("/clientes/{telefone}")
    def cliente(telefone: str) -> dict[str, Any]:
        return obter().cliente(telefone)

    @api.put("/clientes/{telefone}")
    def salvar_cliente(telefone: str, dados: DadosCliente) -> dict[str, Any]:
        return mudar(lambda p: p.salvar_cliente(telefone, dados, nova=False))

    @api.delete("/clientes/{telefone}")
    def apagar_cliente(telefone: str, confirmado: bool = False) -> dict[str, Any]:
        em_aberto = mudar(lambda p: p.apagar_cliente(telefone, confirmado))
        return {"apagado": not em_aberto, "em_aberto": em_aberto}

    # pacotes
    @api.post("/pacotes")
    def novo_pacote(dados: DadosPacote) -> dict[str, str]:
        return {"id": mudar(lambda p: p.vendas.salvar_pacote(None, dados))}

    @api.put("/pacotes/{id_pacote}")
    def salvar_pacote(id_pacote: str, dados: DadosPacote) -> dict[str, str]:
        return {"id": mudar(lambda p: p.vendas.salvar_pacote(id_pacote, dados))}

    @api.delete("/pacotes/{id_pacote}")
    def tirar_pacote(id_pacote: str) -> dict[str, bool]:
        mudar(lambda p: p.vendas.tirar_pacote(id_pacote))
        return {"ok": True}

    @api.put("/cobranca")
    def cobranca(dados: DadosCobranca) -> dict[str, bool]:
        mudar(lambda p: p.vendas.salvar_cobranca(dados))
        return {"ok": True}

    @api.get("/vendas")
    def vendas() -> list[dict[str, Any]]:
        return obter().vendas.listar()

    @api.post("/vendas")
    def vender(dados: DadosVenda) -> dict[str, Any]:
        return mudar(lambda p: p.vendas.vender(dados))

    @api.delete("/vendas/{id_venda}")
    def apagar_venda(id_venda: str) -> dict[str, bool]:
        mudar(lambda p: p.vendas.apagar(id_venda))
        return {"ok": True}

    @api.put("/vendas/{id_venda}/parcelas/{numero}")
    def pagar(id_venda: str, numero: int, pedido: PedidoPagamento) -> dict[str, Any]:
        return mudar(lambda p: p.vendas.pagar(id_venda, numero, pedido.forma))

    @api.post("/agendamentos/{id_evento}/sessao")
    def descontar(id_evento: str) -> dict[str, int]:
        return {"restam": mudar(lambda p: p.vendas.descontar(id_evento))}

    @api.delete("/agendamentos/{id_evento}/sessao")
    def desfazer_desconto(id_evento: str) -> dict[str, int]:
        return {"restam": mudar(lambda p: p.vendas.desfazer_desconto(id_evento))}

    # cadastro do salão
    @api.post("/servicos")
    def novo_servico(dados: DadosServico) -> dict[str, str]:
        return {"id": mudar(lambda p: p.salvar_servico(None, dados))}

    @api.put("/servicos/{id_servico}")
    def salvar_servico(id_servico: str, dados: DadosServico) -> dict[str, str]:
        return {"id": mudar(lambda p: p.salvar_servico(id_servico, dados))}

    @api.delete("/servicos/{id_servico}")
    def tirar_servico(id_servico: str, confirmado: bool = False) -> dict[str, Any]:
        return mudar(lambda p: p.tirar_servico(id_servico, confirmado))

    @api.put("/horarios")
    def horarios(dados: dict[str, list[Faixa]]) -> dict[str, bool]:
        mudar(lambda p: p.salvar_horarios(dados))
        return {"ok": True}

    @api.post("/perguntas")
    def nova_pergunta(dados: DadosPergunta) -> dict[str, str]:
        return {"id": mudar(lambda p: p.salvar_pergunta(None, dados))}

    @api.put("/perguntas/{id_pergunta}")
    def salvar_pergunta(id_pergunta: str, dados: DadosPergunta) -> dict[str, str]:
        return {"id": mudar(lambda p: p.salvar_pergunta(id_pergunta, dados))}

    @api.delete("/perguntas/{id_pergunta}")
    def apagar_pergunta(id_pergunta: str) -> dict[str, bool]:
        mudar(lambda p: p.apagar_pergunta(id_pergunta))
        return {"ok": True}

    # produtos e encomendas
    @api.post("/produtos")
    def novo_produto(dados: DadosProduto) -> dict[str, str]:
        return {"id": mudar(lambda p: p.produtos.salvar(None, dados))}

    @api.put("/produtos/{id_produto}")
    def salvar_produto(id_produto: str, dados: DadosProduto) -> dict[str, str]:
        return {"id": mudar(lambda p: p.produtos.salvar(id_produto, dados))}

    @api.get("/encomendas")
    def encomendas() -> dict[str, Any]:
        return obter().produtos.listar()

    @api.post("/encomendas")
    def encomendar(dados: DadosEncomenda) -> dict[str, Any]:
        return mudar(lambda p: p.produtos.encomendar(dados))

    @api.post("/compras")
    def comprar(pedido: PedidoCompra) -> dict[str, int]:
        return {"compradas": mudar(lambda p: p.produtos.comprar(pedido.ids))}

    @api.post("/chegadas")
    def chegou(dados: DadosChegada) -> dict[str, Any]:
        return mudar(lambda p: p.produtos.chegou(dados))

    @api.put("/encomendas/{id_encomenda}/entrega")
    def entregar(id_encomenda: str, dados: DadosEntrega) -> dict[str, bool]:
        mudar(lambda p: p.produtos.entregar(id_encomenda, dados.forma))
        return {"ok": True}

    @api.delete("/encomendas/{id_encomenda}")
    def cancelar_encomenda(id_encomenda: str) -> dict[str, bool]:
        mudar(lambda p: p.produtos.cancelar(id_encomenda))
        return {"ok": True}

    # conversas
    @api.get("/conversas")
    def conversas() -> list[dict[str, Any]]:
        return obter().conversas()

    @api.post("/conversas/{telefone}/devolver")
    def devolver(telefone: str) -> dict[str, bool]:
        mudar(lambda p: p.devolver(telefone))
        return {"ok": True}

    app.include_router(publico)
    app.include_router(api)


def _so_cliente(dados: PedidoNovaCliente) -> DadosCliente:
    return DadosCliente(nome=dados.nome, convites=dados.convites)
