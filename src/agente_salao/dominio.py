"""Entidades do domínio (ver docs/sdd/03-dominio.md)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator

DIAS = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]


class Servico(BaseModel):
    id: str
    nome: str
    duracao_min: int = Field(gt=0)
    preco: float | None = None
    sinonimos: list[str] = []
    max_simultaneos: int = Field(default=1, ge=1, le=10)
    descricao: str = ""
    observacoes: str = ""
    preco_a_partir: bool = False
    retoque_dias: int | None = Field(default=None, ge=10, le=365)  # vazio: sem convite (015)


class PerguntaFrequente(BaseModel):
    id: str
    tema: str
    resposta: str
    palavras: list[str] = []


class Pacote(BaseModel):
    id: str
    nome: str
    servico_id: str
    sessoes: int = Field(ge=1)
    preco: float = Field(gt=0)


class Produto(BaseModel):
    id: str
    nome: str
    linha: str = ""
    tamanho: str = ""
    preco: float = Field(gt=0)
    descricao: str = ""
    ativo: bool = True


class Faixa(BaseModel):
    inicio: time
    fim: time

    @field_validator("fim")
    @classmethod
    def _fim_depois(cls, v: time, info: Any) -> time:
        inicio = info.data.get("inicio")
        if inicio and v <= inicio:
            raise ValueError("o fim da faixa deve ser depois do início")
        return v


class ConfiguracaoSalao(BaseModel):
    nome: str
    fuso: str = "America/Sao_Paulo"
    telefone_dono: str = ""
    servicos: list[Servico] = Field(min_length=1)
    horario_funcionamento: dict[str, list[Faixa]]
    intervalo_minutos: int = 15
    antecedencia_minima_min: int = 60
    horizonte_dias: int = 30
    antecedencia_cancelamento_horas: int = 2
    horas_lembrete: int = 24
    perguntas_frequentes: list[PerguntaFrequente] = []
    pacotes: list[Pacote] = []  # spec 016
    produtos: list[Produto] = []  # spec 017
    chave_pix: str = ""
    lembrete_parcela: bool = False
    dias_lembrete_parcela: int = Field(default=3, ge=1, le=15)

    @field_validator("horario_funcionamento")
    @classmethod
    def _dias_validos(cls, v: dict[str, list[Faixa]]) -> dict[str, list[Faixa]]:
        invalidos = set(v) - set(DIAS)
        if invalidos:
            raise ValueError(f"dias inválidos: {sorted(invalidos)}; use {DIAS}")
        return v

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.fuso)

    def faixas(self, dia: date) -> list[Faixa]:
        return self.horario_funcionamento.get(DIAS[dia.weekday()], [])

    def servico(self, servico_id: str) -> Servico | None:
        return next((s for s in self.servicos if s.id == servico_id), None)

    def produto(self, produto_id: str) -> Produto | None:
        return next((p for p in self.produtos if p.id == produto_id), None)

    def pergunta(self, pergunta_id: str) -> PerguntaFrequente | None:
        return next((p for p in self.perguntas_frequentes if p.id == pergunta_id), None)


@dataclass
class Agendamento:
    id_evento: str
    inicio: datetime
    fim: datetime
    titulo: str = ""
    telefone: str = ""
    nome_cliente: str = ""
    servico_id: str = ""
    status: str = "confirmado"
    lembrete_enviado: bool = False
    criado_pelo_agente: bool = False


@dataclass
class NovoAgendamento:
    inicio: datetime
    fim: datetime
    telefone: str
    nome_cliente: str
    servico: Servico


@dataclass
class MensagemRecebida:
    id: str
    contato: str
    texto: str
    tipo: str = "text"
    nome_perfil: str = ""
    midia_id: str = ""  # áudio, foto, vídeo, documento, figurinha (spec 003)
    arquivo: str = ""  # nome do documento
    detalhe: str = ""  # link do mapa ou dados do contato: só para o dono (spec 013)


@dataclass
class Interpretacao:
    intencao: str = "outro"
    servico: str | None = None
    data: date | None = None
    hora: time | None = None
    periodo: str | None = None
    opcao: int | None = None
    confianca: float = 1.0
    pergunta: str | None = None  # id da pergunta frequente ou "lista_servicos"
    fora_da_lista: bool = False  # dúvida sobre procedimento não cadastrado
    produtos: list[str] = field(default_factory=list)  # ids do catálogo (spec 017)
    quantidade: int | None = None
    motivo: str | None = None  # por que precisa de uma pessoa (spec 012)


@dataclass
class Conversa:
    contato: str
    estado: str = "livre"  # livre | escolhendo_horario | escolhendo_produto | pedindo_nome |
    # confirmando | com_humano
    acao: str | None = None  # marcar | remarcar | cancelar | lembrete | convites | convite |
    # produto | encomendar | cancelar_encomenda
    servico_id: str | None = None
    opcoes: list[str] = field(default_factory=list)  # ISO datetimes oferecidos
    escolhido: str | None = None
    alvo_evento: str | None = None
    falhas: int = 0
    produto_id: str | None = None  # encomenda em andamento (spec 017)
    quantidade: int | None = None
    preco_mostrado: float | None = None
    itens: list[str] = field(default_factory=list)  # ids da lista numerada
    motivo_humano: str | None = None
    humano_desde: str | None = None  # quando passou para o dono (spec 007)
    procuracao_telefone: str | None = None
    procuracao_nome: str | None = None
    nome_dispensado: bool = False
    fora_assunto: int = 0  # assuntos fora do salão nesta conversa (spec 012)
    despediu: bool = False  # já retribuiu agradecimento ou despedida: não prolongar
    atualizada_em: str | None = None
    # Arquivos que o dono recebe se a conversa passar para ele (spec 013); só a referência
    midias: list[dict[str, str]] = field(default_factory=list)

    def reiniciar(self) -> None:
        contato, proc_t, proc_n = self.contato, self.procuracao_telefone, self.procuracao_nome
        midias = self.midias
        self.__init__(contato)  # type: ignore[misc]
        self.midias = midias
        self.procuracao_telefone, self.procuracao_nome = proc_t, proc_n

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> Conversa:
        campos = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in campos})


@dataclass
class Lote:
    """Mensagens de um contato que esperam uma resposta só (spec 012)."""

    id: str
    contato: str
    responder_em: str  # ISO
    mensagens: list[dict[str, Any]] = field(default_factory=list)
    estado: str = "aguardando"  # aguardando | processando | enviando
    saidas: list[dict[str, Any]] = field(default_factory=list)  # respostas ainda não enviadas
    conversa_antes: dict[str, Any] | None = None  # para refazer se o serviço cair no meio
    agendado: bool = False  # False: o reenvio da Meta ainda precisa agendar a resposta

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict[str, Any]) -> Lote:
        campos = cls.__dataclass_fields__
        return cls(**{k: v for k, v in d.items() if k in campos})
