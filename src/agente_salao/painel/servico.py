"""Regras do painel, sem HTTP: agenda, clientes, cadastro do salão e conversas."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from pydantic import Field, field_validator

from .. import encomendas, pacotes, retoque
from ..agente.agente import fmt_quando, trava_agenda
from ..agente.textos import normalizar
from ..atendimento import devolver_ao_agente
from ..avisos import avisar_cliente
from ..disponibilidade import cabe, horarios_livres, janela_do_dia, ocupacoes_de
from ..dominio import (
    DIAS,
    Agendamento,
    ConfiguracaoSalao,
    Faixa,
    NovoAgendamento,
    PerguntaFrequente,
    Servico,
)
from ..exclusao import FUTURO, HISTORICO, apagar_cliente, pendencias
from .base import ErroPainel, Texto, novo_id, telefone_valido
from .produtos import Produtos
from .vendas import Vendas

if TYPE_CHECKING:
    from ..agente.agente import Agente

log = logging.getLogger(__name__)


class DadosServico(Texto):
    nome: str = Field(min_length=1, max_length=60)
    duracao_min: int = Field(ge=5, le=600)
    preco: float | None = Field(default=None, ge=0, le=100000)
    preco_a_partir: bool = False
    descricao: str = Field(default="", max_length=500)
    observacoes: str = Field(default="", max_length=500)
    sinonimos: list[str] = Field(default=[], max_length=30)
    max_simultaneos: int = Field(default=1, ge=1, le=10)
    retoque_dias: int | None = Field(default=None, ge=10, le=365)


class DadosPergunta(Texto):
    tema: str = Field(min_length=1, max_length=80)
    resposta: str = Field(min_length=1, max_length=1000)
    palavras: list[str] = Field(min_length=1, max_length=30)

    @field_validator("palavras")
    @classmethod
    def _sem_vazias(cls, v: list[str]) -> list[str]:
        limpas = [p.strip() for p in v if p.strip()]
        if not limpas:
            raise ValueError("informe ao menos uma palavra")
        return limpas


class DadosMarcacao(Texto):
    telefone: str = Field(max_length=30)
    nome: str = Field(min_length=1, max_length=80)
    servico: str
    inicio: datetime


class DadosCliente(Texto):
    nome: str = Field(min_length=1, max_length=80)
    convites: bool | None = None


class Painel:
    def __init__(
        self, agente: Agente, modelo_cliente: str, modelo_chegada: str = "encomenda_chegou"
    ) -> None:
        self.agente, self.modelo_cliente = agente, modelo_cliente
        self.vendas = Vendas(self)
        self.produtos = Produtos(self, modelo_chegada)

    @property
    def config(self) -> ConfiguracaoSalao:
        return self.agente.config

    def _agora(self) -> datetime:
        return self.agente.relogio.agora()

    def _ler_agenda(self, consulta: Callable[[], Any]) -> Any:
        """Falha na agenda vira erro visível, nunca uma agenda vazia."""
        try:
            return consulta()
        except Exception as e:
            log.exception("Painel: falha na agenda")
            raise ErroPainel(
                "Não consegui acessar a agenda do Google. Tente de novo em instantes.", 502
            ) from e

    def _registrar(self, acao: str, **dados: Any) -> None:
        self.agente.repo.registrar_auditoria(f"painel_{acao}", dados)

    # ------------------------------------------------------------------ agenda
    def _evento(self, e: Agendamento) -> dict[str, Any]:
        servico = self.config.servico(e.servico_id)
        tz = self.config.tz
        return {
            "id": e.id_evento,
            "inicio": e.inicio.astimezone(tz).isoformat(),
            "fim": e.fim.astimezone(tz).isoformat(),
            "titulo": e.titulo or "Sem título",
            "cliente": e.nome_cliente,
            "telefone": e.telefone,
            "servico": e.servico_id,
            "servico_nome": servico.nome if servico else "",
            "confirmado": e.status == "confirmado_cliente",
            # Só o que o agente ou o painel criou, ainda por vir e com cliente
            "editavel": e.criado_pelo_agente and bool(e.telefone) and e.fim > self._agora(),
            "passado": e.criado_pelo_agente and bool(e.telefone) and e.fim <= self._agora(),
            "faltou": e.status == "faltou",
        }

    def agenda(self, dia: date) -> list[dict[str, Any]]:
        eventos = self._ler_agenda(
            lambda: self.agente.cal.sobrepostos(*janela_do_dia(self.config, dia))
        )
        return self._com_pacotes([self._evento(e) for e in eventos])

    def _com_pacotes(self, eventos: list[dict[str, Any]], cliente: str = "") -> list[dict]:
        """Diz, em cada horário que já passou, se dá para descontar uma sessão."""
        if any(e["passado"] for e in eventos):
            vendas = self.agente.repo.listar_registros(pacotes.COLECAO, cliente)
            for e in eventos:
                if e["passado"]:
                    e["pacote"] = self.vendas.situacao(e, vendas)
        return eventos

    def _servico(self, id_servico: str) -> Servico:
        servico = self.config.servico(id_servico)
        if not servico:
            raise ErroPainel("Esse serviço não está mais no cadastro.")
        return servico

    def livres(self, id_servico: str, dia: date, ignorar: str = "") -> list[str]:
        servico = self._servico(id_servico)
        eventos = self._ler_agenda(
            lambda: self.agente.cal.sobrepostos(*janela_do_dia(self.config, dia))
        )
        ocupacoes = [
            o for o in ocupacoes_de(self.config, eventos) if not ignorar or o.id_evento != ignorar
        ]
        horas = horarios_livres(self.config, servico, ocupacoes, dia, self._agora())
        return [h.strftime("%H:%M") for h in horas]

    def _conferir_vaga(
        self, inicio: datetime, fim: datetime, limite: int, ignorar: str = ""
    ) -> None:
        """O dono pode marcar fora do expediente, mas não passar do limite do serviço."""
        if inicio < self._agora():
            raise ErroPainel("Esse horário já passou.")
        eventos = self._ler_agenda(lambda: self.agente.cal.sobrepostos(inicio, fim))
        ocupacoes = [
            o for o in ocupacoes_de(self.config, eventos) if not ignorar or o.id_evento != ignorar
        ]
        if not cabe(inicio, fim, limite, ocupacoes):
            raise ErroPainel("Esse horário já está ocupado. Escolha outro.", 409)

    def _local(self, quando: datetime) -> datetime:
        tz = self.config.tz
        return quando.astimezone(tz) if quando.tzinfo else quando.replace(tzinfo=tz)

    def marcar(self, dados: DadosMarcacao) -> dict[str, Any]:
        tel, servico = telefone_valido(dados.telefone), self._servico(dados.servico)
        inicio = self._local(dados.inicio)
        fim = inicio + timedelta(minutes=servico.duracao_min)
        with trava_agenda:
            self._conferir_vaga(inicio, fim, servico.max_simultaneos)
            novo = NovoAgendamento(inicio, fim, tel, dados.nome, servico)
            ag = self._ler_agenda(lambda: self.agente.cal.criar(novo))
        self.agente.repo.salvar_nome_cliente(tel, dados.nome)
        retoque.registrar_marcacao(self.agente, tel)
        self._registrar("marcou", evento=ag.id_evento, cliente=tel, inicio=inicio.isoformat())
        return self._evento(ag)

    def _agendamento(self, id_evento: str) -> Agendamento:
        ag = self._ler_agenda(lambda: self.agente.cal.obter(id_evento))
        if not ag:
            raise ErroPainel("Esse horário não está mais na agenda.", 404)
        if not self._evento(ag)["editavel"]:
            raise ErroPainel("Esse evento só pode ser mudado no Google Agenda.", 403)
        return ag

    def remarcar(self, id_evento: str, para: datetime, avisar: bool) -> dict[str, Any]:
        ag = self._agendamento(id_evento)
        inicio = self._local(para)
        fim = inicio + (ag.fim - ag.inicio)
        servico = self.config.servico(ag.servico_id)
        with trava_agenda:
            self._conferir_vaga(inicio, fim, servico.max_simultaneos if servico else 1, id_evento)
            novo = self._ler_agenda(lambda: self.agente.cal.mover(id_evento, inicio, fim))
        self._registrar(
            "remarcou",
            evento=id_evento,
            cliente=ag.telefone,
            antes=ag.inicio.isoformat(),
            inicio=inicio.isoformat(),
        )
        aviso = self._avisar(ag, f"foi remarcado para {fmt_quando(inicio)}") if avisar else None
        return {**self._evento(novo), "avisada": aviso}

    def cancelar(self, id_evento: str, avisar: bool) -> dict[str, Any]:
        ag = self._agendamento(id_evento)
        self._ler_agenda(lambda: self.agente.cal.cancelar(id_evento))
        self._registrar(
            "cancelou", evento=id_evento, cliente=ag.telefone, inicio=ag.inicio.isoformat()
        )
        quando = fmt_quando(ag.inicio.astimezone(self.config.tz))
        return {"avisada": self._avisar(ag, f"de {quando} foi cancelado") if avisar else None}

    def marcar_falta(self, id_evento: str, faltou: bool) -> None:
        ag = self._ler_agenda(lambda: self.agente.cal.obter(id_evento))
        if not ag or not self._evento(ag)["passado"]:
            raise ErroPainel("Só dá para marcar falta em um horário que já passou.")
        status = "faltou" if faltou else "confirmado"
        self._ler_agenda(lambda: self.agente.cal.atualizar(id_evento, {"status": status}))
        self._registrar("falta", evento=id_evento, cliente=ag.telefone, faltou=faltou)

    def convites(self) -> list[dict[str, Any]]:
        nomes = {c["telefone"]: c["nome"] for c in self.agente.repo.listar_clientes()}
        lista = sorted(
            self.agente.repo.listar_registros(retoque.COLECAO), key=lambda c: c["em"], reverse=True
        )
        return [
            {
                "cliente": nomes.get(c["cliente"]) or "",
                "telefone": c["cliente"],
                "em": c["em"],
                "servicos": [s.nome for i in c["servicos"] if (s := self.config.servico(i))],
                "marcou_em": c["marcou_em"],
            }
            for c in lista[:100]
        ]

    def _avisar(self, ag: Agendamento, situacao: str) -> bool:
        servico = self.config.servico(ag.servico_id)
        nome, do = ag.nome_cliente or "cliente", servico.nome if servico else "atendimento"
        try:
            avisar_cliente(
                self.agente,
                ag.telefone,
                f"Olá, {nome}! Seu horário de {do} no {self.config.nome} {situacao}. "
                "Se precisar de algo, é só responder por aqui.",
                self.modelo_cliente,
                [nome, do, situacao],
            )
        except Exception:  # noqa: BLE001 - a agenda já mudou: o dono precisa saber que não avisou
            log.exception("Painel: falha ao avisar a cliente")
            return False
        return True

    # ------------------------------------------------------------------ clientes
    def clientes(self, busca: str) -> list[dict[str, Any]]:
        nome, digitos = normalizar(busca).strip(), re.sub(r"\D", "", busca)
        dono = self.config.telefone_dono
        achadas = [
            c
            for c in self.agente.repo.listar_clientes()
            if c["telefone"] != dono
            and (
                not nome
                or nome in normalizar(c["nome"] or "")
                or (digitos and digitos in c["telefone"])
            )
        ]
        return sorted(achadas, key=lambda c: normalizar(c["nome"] or "~"))

    def _eventos_da_cliente(self, tel: str) -> list[Agendamento]:
        return self._ler_agenda(
            lambda: self.agente.cal.agendamentos_do_cliente(tel, self._agora() - HISTORICO)
        )

    def cliente(self, telefone: str) -> dict[str, Any]:
        c = self.agente.repo.obter_cliente(telefone)
        if not c:
            raise ErroPainel("Cliente não encontrada.", 404)
        agora, eventos = self._agora(), self._eventos_da_cliente(telefone)
        return {
            **c,
            "futuros": [self._evento(e) for e in eventos if e.fim > agora],
            "passados": self._com_pacotes(
                [self._evento(e) for e in reversed(eventos) if e.fim <= agora], telefone
            ),
            "encomendas": encomendas.abertas(self.agente, telefone),
            "vendas": [
                self.vendas.ver(v, c["nome"]) for v in pacotes.ativas(self.agente, telefone)
            ],
        }

    def salvar_cliente(self, telefone: str, dados: DadosCliente, nova: bool) -> dict[str, Any]:
        tel = telefone_valido(telefone) if nova else telefone
        antes = self.agente.repo.obter_cliente(tel)
        if nova and antes:
            raise ErroPainel(f"Esse telefone já está no cadastro: {antes['nome']}.", 409)
        if not nova and not antes:
            raise ErroPainel("Cliente não encontrada.", 404)
        self.agente.repo.salvar_nome_cliente(tel, dados.nome)
        if dados.convites != (antes or {}).get("convites"):
            self.agente.repo.salvar_convites(tel, dados.convites, self._agora().isoformat())
        mudou = [k for k, v in dados.model_dump().items() if v != (antes or {}).get(k)]
        self._registrar("salvou_cliente", cliente=tel, mudou=mudou)
        return self.agente.repo.obter_cliente(tel) or {}

    def apagar_cliente(self, telefone: str, confirmado: bool = False) -> list[str]:
        """Devolve o que ficou em aberto; nesse caso, só apaga se o dono confirmar."""
        if telefone == self.config.telefone_dono:
            raise ErroPainel("Esse é o seu telefone.")
        futuro = next(
            (e for e in self._eventos_da_cliente(telefone) if e.fim > self._agora()), None
        )
        if futuro:
            quando = fmt_quando(futuro.inicio.astimezone(self.config.tz))
            raise ErroPainel(f"Ela tem horário em {quando}. Cancele antes de apagar os dados.", 409)
        em_aberto = pendencias(self.agente, telefone)
        if em_aberto and not confirmado:
            return em_aberto
        apagar_cliente(self.agente, telefone)
        return []

    # ------------------------------------------------------------------ cadastro do salão
    def salao(self) -> dict[str, Any]:
        return self.config.model_dump(
            mode="json",
            include={
                "nome",
                "servicos",
                "horario_funcionamento",
                "perguntas_frequentes",
                "pacotes",
                "produtos",
                "chave_pix",
                "lembrete_parcela",
                "dias_lembrete_parcela",
            },
        )

    def _salvar_config(self, acao: str, item: str, **mudanca: Any) -> None:
        nova = self.config.model_copy(update=mudanca)
        self.agente.repo.salvar_configuracao(nova)
        self.agente.config = nova  # só depois de guardar
        self._registrar(acao, item=item)

    def salvar_servico(self, id_servico: str | None, dados: DadosServico) -> str:
        servicos = list(self.config.servicos)
        nomes = {normalizar(s.nome) for s in servicos if s.id != id_servico}
        if normalizar(dados.nome) in nomes:
            raise ErroPainel("Já existe um serviço com esse nome.", 409)
        if id_servico is None:
            id_servico = novo_id(dados.nome, {s.id for s in servicos})
            servicos.append(Servico(id=id_servico, **dados.model_dump()))
            mudou = ["novo"]
        else:
            atual = self._servico(id_servico)
            novo = Servico(id=id_servico, **dados.model_dump())
            mudou = [
                f"{c}: {getattr(atual, c)} -> {getattr(novo, c)}"
                for c in DadosServico.model_fields
                if getattr(atual, c) != getattr(novo, c)
            ]
            servicos = [novo if s.id == id_servico else s for s in servicos]
        self._salvar_config(
            "salvou_servico", f"{id_servico}: {'; '.join(mudou)}", servicos=servicos
        )
        return id_servico

    def tirar_servico(self, id_servico: str, confirmado: bool) -> dict[str, Any]:
        servico = self._servico(id_servico)
        if len(self.config.servicos) == 1:
            raise ErroPainel("O salão precisa ter pelo menos um serviço.")
        agora = self._agora()
        eventos = self._ler_agenda(
            lambda: self.agente.cal.agendamentos_entre(agora, agora + FUTURO)
        )
        futuros = sum(e.criado_pelo_agente and e.servico_id == id_servico for e in eventos)
        if confirmado:
            restantes = [s for s in self.config.servicos if s.id != id_servico]
            self._salvar_config("tirou_servico", servico.nome, servicos=restantes)
        return {"tirado": confirmado, "futuros": futuros}

    def salvar_horarios(self, horarios: dict[str, list[Faixa]]) -> None:
        if set(horarios) - set(DIAS):
            raise ErroPainel("Dia da semana inválido.")
        limpos = {}
        for dia in DIAS:
            faixas = sorted(horarios.get(dia, []), key=lambda f: f.inicio)
            if any(b.inicio < a.fim for a, b in zip(faixas, faixas[1:], strict=False)):
                raise ErroPainel(f"Os horários de {dia} se sobrepõem.")
            limpos[dia] = faixas
        if not any(limpos.values()):
            raise ErroPainel("Informe o horário de pelo menos um dia.")
        resumo = "; ".join(
            f"{d} {' '.join(f'{f.inicio:%H:%M}-{f.fim:%H:%M}' for f in fs) or 'fechado'}"
            for d, fs in limpos.items()
        )
        self._salvar_config("salvou_horarios", resumo, horario_funcionamento=limpos)

    def salvar_pergunta(self, id_pergunta: str | None, dados: DadosPergunta) -> str:
        perguntas = list(self.config.perguntas_frequentes)
        ids = {p.id for p in perguntas}
        if id_pergunta is None:
            # "lista_servicos" é reservado pelo interpretador
            id_pergunta = novo_id(dados.tema, ids | {"lista_servicos", "lista_produtos"})
            perguntas.append(PerguntaFrequente(id=id_pergunta, **dados.model_dump()))
        elif id_pergunta in ids:
            nova = PerguntaFrequente(id=id_pergunta, **dados.model_dump())
            perguntas = [nova if p.id == id_pergunta else p for p in perguntas]
        else:
            raise ErroPainel("Pergunta não encontrada.", 404)
        self._salvar_config("salvou_pergunta", id_pergunta, perguntas_frequentes=perguntas)
        return id_pergunta

    def apagar_pergunta(self, id_pergunta: str) -> None:
        restantes = [p for p in self.config.perguntas_frequentes if p.id != id_pergunta]
        self._salvar_config("apagou_pergunta", id_pergunta, perguntas_frequentes=restantes)

    # ------------------------------------------------------------------ conversas
    def conversas(self) -> list[dict[str, Any]]:
        lista = [
            {
                "telefone": c.contato,
                "nome": self.agente.repo.obter_nome_cliente(c.contato) or "",
                "motivo": c.motivo_humano or "",
                "desde": c.humano_desde or c.atualizada_em,
            }
            for c in self.agente.repo.conversas_com_humano()
            if c.contato != self.config.telefone_dono
        ]
        return sorted(lista, key=lambda c: c["desde"] or "")

    def devolver(self, telefone: str) -> None:
        c = self.agente.repo.obter_conversa(telefone)
        if not c or c.estado != "com_humano":
            raise ErroPainel("Essa conversa já está com o agente.", 404)
        devolver_ao_agente(self.agente, telefone)
