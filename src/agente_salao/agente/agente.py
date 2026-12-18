"""Máquina de estados do agente de conversa (specs 003, 004, 005, 006, 010 e 011)."""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from ..armazenamento import Repositorio
from ..calendario import Calendario
from ..disponibilidade import cabe, horarios_livres, janela_do_dia, ocupacoes_de
from ..dominio import (
    Agendamento,
    ConfiguracaoSalao,
    Conversa,
    Interpretacao,
    MensagemRecebida,
    NovoAgendamento,
    Servico,
)
from ..relogio import Relogio
from ..transcricao import Transcritor, TranscritorDesligado
from ..whatsapp import CanalMensagens
from .interpretador import LISTA_SERVICOS, Contexto, Interpretador
from .textos import (
    data_por_extenso,
    desistiu,
    extrair_nome,
    normalizar,
    remover_dados_pessoais,
)

log = logging.getLogger(__name__)

EXPIRA_CONVERSA = timedelta(hours=2)
EXPIRA_HUMANO = timedelta(hours=12)
MAX_OPCOES = 3
DIAS_BUSCA = 14
_trava_agenda = threading.Lock()

# Tipos de mensagem do WhatsApp que não são texto (spec 003)
NOMES_MIDIA = {
    "audio": "áudio",
    "image": "foto",
    "video": "vídeo",
    "document": "documento",
    "location": "localização",
    "contacts": "contato",
}
IGNORADOS = ("reaction", "sticker")  # reações e figurinhas não pedem resposta

AJUDA_DONO = (
    "Comandos do dono:\n"
    "#agenda — horários de hoje e amanhã\n"
    "#assumir <telefone> — você assume a conversa\n"
    "#devolver <telefone> — devolve a conversa ao agente\n"
    "#responder <telefone>: <texto> — responde ao cliente\n"
    "#marcar <telefone> <nome>: <pedido> — marca para um cliente (continue a conversa aqui)\n"
    "#servicos — lista serviços, duração e atendimentos simultâneos\n"
    "#simultaneo <serviço> <número> — clientes ao mesmo tempo (1 = um por vez)\n"
    "#ajuda — esta lista"
)


def fmt_hora(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def fmt_quando(dt: datetime) -> str:
    return f"{data_por_extenso(dt.date())}, às {fmt_hora(dt)}"


@dataclass
class Turno:
    """Contexto de uma mensagem: quem é o cliente e para quem vão as respostas."""

    msg: MensagemRecebida
    conversa: Conversa
    cliente_tel: str
    cliente_nome: str
    pelo_dono: bool
    respostas: list[str]
    nome_salvo: bool = False
    de_audio: bool = False

    def dizer(self, texto: str) -> None:
        self.respostas.append(texto)


class Agente:
    def __init__(
        self,
        config: ConfiguracaoSalao,
        calendario: Calendario,
        canal: CanalMensagens,
        repositorio: Repositorio,
        interpretador: Interpretador,
        relogio: Relogio,
        transcritor: Transcritor | None = None,
        confianca_minima: float = 0.6,
    ) -> None:
        self.config = config
        self.cal = calendario
        self.canal = canal
        self.repo = repositorio
        self.interp = interpretador
        self.relogio = relogio
        self.transcritor = transcritor or TranscritorDesligado()
        self.confianca_minima = confianca_minima

    # ------------------------------------------------------------------ entrada
    def processar(self, msg: MensagemRecebida) -> None:
        dono = self.config.telefone_dono
        if dono and msg.contato == dono and msg.texto.startswith("#"):
            from ..atendimento import executar_comando_dono

            executar_comando_dono(self, msg.texto)
            return

        if msg.tipo in IGNORADOS:
            return
        problema = self._preparar_texto(msg)
        conversa = self._carregar_conversa(msg.contato)
        agora = self.relogio.agora()
        if conversa.estado == "com_humano":
            self._salvar(conversa)
            if dono and msg.contato != dono:
                nome = msg.nome_perfil or "cliente"
                self.canal.enviar_texto(dono, f"[{nome} {msg.contato}] {self._resumo(msg)}")
            return

        pelo_dono = bool(dono and msg.contato == dono and conversa.procuracao_telefone)
        nome_salvo = None if pelo_dono else self.repo.obter_nome_cliente(msg.contato)
        turno = Turno(
            msg=msg,
            conversa=conversa,
            cliente_tel=conversa.procuracao_telefone if pelo_dono else msg.contato,
            cliente_nome=(conversa.procuracao_nome if pelo_dono else nome_salvo or msg.nome_perfil)
            or "Cliente",
            pelo_dono=pelo_dono,
            respostas=[],
            nome_salvo=bool(nome_salvo),
            de_audio=msg.tipo == "audio",
        )
        if problema or not msg.texto:
            self._nao_deu_para_entender(turno, problema or "mensagem sem texto")
        elif conversa.estado == "pedindo_nome" and not pelo_dono:
            self._receber_nome(turno)  # o nome não passa pelo modelo de IA (spec 010)
        else:
            contexto = Contexto(
                hoje=agora.date(),
                estado=conversa.estado,
                servicos=self.config.servicos,
                qtd_opcoes=len(conversa.opcoes),
                perguntas=self.config.perguntas_frequentes,
            )
            nomes = [n for n in (msg.nome_perfil, turno.cliente_nome) if n and n != "Cliente"]
            texto_limpo = remover_dados_pessoais(msg.texto, nomes)
            interp = self.interp.interpretar(texto_limpo, contexto)
            self._decidir(turno, interp)
        self._salvar(conversa)
        for r in turno.respostas:
            self.canal.enviar_texto(msg.contato, r)

    # ------------------------------------------------------------------ áudio e mídia
    def _preparar_texto(self, msg: MensagemRecebida) -> str | None:
        """Põe em msg.texto a transcrição do áudio. Devolve o motivo quando não dá para seguir.

        Em foto, vídeo e documento, msg.texto já é a legenda (vem do webhook).
        """
        if msg.tipo == "text":
            return None
        if msg.tipo != "audio":
            return None if msg.texto else f"{self._nome_midia(msg)} sem legenda"
        try:
            audio = self.canal.baixar_midia(msg.midia_id) if msg.midia_id else None
        except Exception:  # noqa: BLE001 - sem o áudio, quem resolve é o dono
            log.exception("Falha ao baixar o áudio %s", msg.id)
            audio = None
        if not audio:
            return "não consegui baixar o áudio"
        transcricao = self.transcritor.transcrever(audio)
        if transcricao is None:
            return "não consegui transcrever o áudio"
        msg.texto = transcricao.texto.strip()
        if not msg.texto:
            return "não reconheci fala no áudio"
        if transcricao.confianca is not None and transcricao.confianca < self.confianca_minima:
            return "a transcrição do áudio ficou incerta"
        return None

    @staticmethod
    def _nome_midia(msg: MensagemRecebida) -> str:
        return NOMES_MIDIA.get(msg.tipo, "mensagem")

    def _resumo(self, msg: MensagemRecebida) -> str:
        """O que o dono lê no aviso: o texto, a transcrição ou a legenda e o tipo da mídia."""
        if msg.tipo == "text":
            return msg.texto
        rotulo = f"({self._nome_midia(msg)})"
        if msg.texto:
            return f"{rotulo} {msg.texto}"
        if msg.tipo == "audio":
            return f"{rotulo} não consegui transcrever; ouça no WhatsApp do salão"
        return f"{rotulo} veja no WhatsApp do salão"

    def _nao_deu_para_entender(self, t: Turno, motivo: str) -> None:
        """Áudio ou mídia que o agente não consegue tratar: nunca pede para escrever."""
        nome_midia = self._nome_midia(t.msg)
        if t.pelo_dono or t.msg.contato == self.config.telefone_dono:
            t.dizer(f"Não consegui seguir: {motivo}.")
            return
        artigo = "sua" if nome_midia in ("foto", "localização", "mensagem") else "seu"
        t.dizer(
            f"Recebi {artigo} {nome_midia}! Vou chamar o responsável do salão para te "
            "responder por aqui em breve."
        )
        self.passar_para_humano(t.conversa, motivo, t.cliente_nome, detalhe=self._resumo(t.msg))

    # ------------------------------------------------------------------ estado
    def _carregar_conversa(self, contato: str) -> Conversa:
        conversa = self.repo.obter_conversa(contato) or Conversa(contato=contato)
        if conversa.atualizada_em:
            parada = self.relogio.agora() - datetime.fromisoformat(conversa.atualizada_em)
            if conversa.estado == "com_humano" and parada > EXPIRA_HUMANO:
                conversa.reiniciar()
            elif conversa.estado != "com_humano" and parada > EXPIRA_CONVERSA:
                conversa.reiniciar()
                conversa.procuracao_telefone = conversa.procuracao_nome = None
        return conversa

    def _salvar(self, conversa: Conversa) -> None:
        conversa.atualizada_em = self.relogio.agora().isoformat()
        self.repo.salvar_conversa(conversa)

    def passar_para_humano(
        self, conversa: Conversa, motivo: str, nome: str = "", detalhe: str = ""
    ) -> None:
        conversa.reiniciar()
        conversa.estado = "com_humano"
        conversa.motivo_humano = motivo
        self._salvar(conversa)
        self.repo.registrar_auditoria(
            "passou_para_humano", {"contato": conversa.contato, "motivo": motivo}
        )
        dono = self.config.telefone_dono
        if dono and dono != conversa.contato:
            self.canal.enviar_texto(
                dono,
                f"Conversa com {nome or 'cliente'} ({conversa.contato}) passou para você. "
                f"Motivo: {motivo}.\n"
                + (f"Mensagem: {detalhe}\n" if detalhe else "")
                + f"Responda com: #responder {conversa.contato}: <texto>\n"
                f"Para devolver ao agente: #devolver {conversa.contato}",
            )

    # ------------------------------------------------------------------ decisão
    def _decidir(self, t: Turno, i: Interpretacao) -> None:
        c = t.conversa
        if i.intencao == "falar_com_humano":
            if t.pelo_dono:
                t.dizer("Você já é o responsável. Use #ajuda para ver os comandos.")
                return
            t.dizer("Certo! Vou chamar o responsável do salão. Ele te responde por aqui em breve.")
            self.passar_para_humano(c, "cliente pediu para falar com uma pessoa", t.cliente_nome)
            t.conversa = c
            return

        if i.intencao == "duvida":
            self._responder_duvida(t, i)
            return

        if c.estado == "confirmando":
            if i.intencao == "confirmar":
                c.falhas = 0
                self._executar_pendente(t)
                return
            if i.intencao == "negar":
                if c.acao == "lembrete":
                    c.estado, c.acao = "livre", None
                    t.dizer(
                        "Tudo bem. Quer remarcar para outro dia ou cancelar? "
                        "Responda REMARCAR ou CANCELAR."
                    )
                    return
                alvo = c.alvo_evento if c.acao in ("remarcar", "cancelar") else None
                servico_id = c.servico_id
                c.reiniciar()
                c.servico_id, c.alvo_evento = servico_id, alvo
                t.dizer("Tudo bem, não mexi em nada. Se quiser outro horário, é só dizer o dia.")
                return

        if c.estado in ("escolhendo_horario", "confirmando") and c.opcoes:
            if i.intencao == "escolher_opcao" and i.opcao and 1 <= i.opcao <= len(c.opcoes):
                self._pedir_confirmacao(t, datetime.fromisoformat(c.opcoes[i.opcao - 1]))
                return
            if (
                i.hora
                and not i.data
                and i.intencao in ("marcar", "escolher_opcao", "outro", "confirmar", "remarcar")
            ):
                dia = datetime.fromisoformat(c.opcoes[0]).date()
                self._tentar_horario(t, dia, i)
                return

        if i.intencao in ("marcar", "escolher_opcao") or (
            i.intencao in ("outro", "confirmar") and (i.data or i.hora or i.servico)
        ):
            self._fluxo_marcar(t, i, acao=c.acao if c.acao == "remarcar" else "marcar")
        elif i.intencao == "remarcar":
            self._fluxo_remarcar(t, i)
        elif i.intencao == "cancelar":
            self._fluxo_cancelar(t)
        elif i.intencao == "consultar":
            self._consultar(t)
        elif i.intencao == "saudacao":
            c.falhas = 0
            nomes = ", ".join(s.nome for s in self.config.servicos)
            t.dizer(
                f"Olá! Sou o assistente do {self.config.nome}. Posso marcar, remarcar, "
                f"cancelar ou consultar seus horários e tirar dúvidas sobre os serviços. "
                f"Serviços: {nomes}. Como posso ajudar?"
            )
        elif i.intencao == "confirmar":
            t.dizer("Não tenho nada pendente para confirmar. Quer marcar um horário?")
        elif t.de_audio and not t.pelo_dono:
            # Áudio transcrito que o agente não entendeu: o dono assume na hora (spec 003)
            t.dizer(
                "Recebi seu áudio! Vou chamar o responsável do salão para te responder "
                "por aqui em breve."
            )
            self.passar_para_humano(
                c, "o agente não entendeu o áudio", t.cliente_nome, detalhe=self._resumo(t.msg)
            )
        else:
            c.falhas += 1
            if c.falhas >= 2 and not t.pelo_dono:
                t.dizer("Não consegui entender. Vou chamar o responsável do salão para te ajudar.")
                self.passar_para_humano(c, "o agente não entendeu o pedido", t.cliente_nome)
            else:
                t.dizer(
                    "Desculpe, não entendi. Posso marcar, remarcar, cancelar ou consultar "
                    "horários e tirar dúvidas sobre os serviços. "
                    'Por exemplo: "quero um corte amanhã à tarde".'
                )

    # ------------------------------------------------------------------ marcar
    def _servico(self, t: Turno, i: Interpretacao) -> Servico | None:
        c = t.conversa
        if i.servico:
            c.servico_id = i.servico
        if not c.servico_id and len(self.config.servicos) == 1:
            c.servico_id = self.config.servicos[0].id
        return self.config.servico(c.servico_id) if c.servico_id else None

    def _fluxo_marcar(self, t: Turno, i: Interpretacao, acao: str) -> None:
        c = t.conversa
        c.acao = acao
        servico = self._servico(t, i)
        if not servico:
            lista = "\n".join(f"- {s.nome} ({s.duracao_min} min)" for s in self.config.servicos)
            t.dizer(f"Qual serviço você quer?\n{lista}")
            c.estado = "livre"
            return
        hoje = self.relogio.agora().date()
        if i.data and i.data < hoje:
            t.dizer("Essa data já passou. Qual outro dia fica bom?")
            return
        if i.data and i.hora:
            self._tentar_horario(t, i.data, i)
        elif i.data:
            self._oferecer(t, servico, i.data, periodo=i.periodo)
        else:
            self._oferecer(t, servico, hoje, periodo=i.periodo, procurar_dias=True, hora=i.hora)

    def _livres_no_dia(
        self, servico: Servico, dia: date, ignorar: str | None = None
    ) -> list[datetime]:
        ini, fim = janela_do_dia(self.config, dia)
        if not self.config.faixas(dia):
            return []
        ocupacoes = ocupacoes_de(self.config, self.cal.sobrepostos(ini, fim))
        if ignorar:
            ocupacoes = [o for o in ocupacoes if o.id_evento != ignorar]
        return horarios_livres(self.config, servico, ocupacoes, dia, self.relogio.agora())

    @staticmethod
    def _remarcando(t: Turno) -> str | None:
        c = t.conversa
        return c.alvo_evento if c.acao == "remarcar" else None

    @staticmethod
    def _filtrar_periodo(horas: list[datetime], periodo: str | None) -> list[datetime]:
        faixas = {"manha": (0, 12), "tarde": (12, 18), "noite": (18, 24)}
        if not periodo or periodo not in faixas:
            return horas
        a, b = faixas[periodo]
        return [h for h in horas if a <= h.hour < b]

    def _oferecer(
        self,
        t: Turno,
        servico: Servico,
        dia: date,
        periodo: str | None = None,
        procurar_dias: bool = False,
        hora=None,
        perto_de: datetime | None = None,
        prefixo: str = "",
    ) -> None:
        c = t.conversa
        dias = DIAS_BUSCA if procurar_dias else 1
        for k in range(dias):
            d = dia + timedelta(days=k)
            livres = self._filtrar_periodo(
                self._livres_no_dia(servico, d, self._remarcando(t)), periodo
            )
            if hora:
                livres = [h for h in livres if h.time() == hora] or livres
            if perto_de:
                livres.sort(key=lambda h: abs((h - perto_de).total_seconds()))
                livres = sorted(livres[:MAX_OPCOES])
            if livres:
                opcoes = livres[:MAX_OPCOES]
                c.opcoes = [h.isoformat() for h in opcoes]
                c.estado = "escolhendo_horario"
                c.falhas = 0
                linhas = "\n".join(f"{n}) {fmt_hora(h)}" for n, h in enumerate(opcoes, 1))
                t.dizer(
                    f"{prefixo}Para {servico.nome} em {data_por_extenso(d)}, tenho:\n{linhas}"
                    "\nResponda com o número da opção ou peça outro dia."
                )
                return
        c.estado = "livre"
        c.opcoes = []
        if procurar_dias:
            t.dizer(
                f"{prefixo}Não encontrei horários livres nos próximos {DIAS_BUSCA} dias. "
                "Vou avisar o responsável do salão."
            )
            if not t.pelo_dono:
                self.passar_para_humano(c, "sem horários livres", t.cliente_nome)
        else:
            t.dizer(
                f"{prefixo}Não tenho horários livres para {servico.nome} em "
                f"{data_por_extenso(dia)}. Quer tentar outro dia?"
            )

    def _tentar_horario(self, t: Turno, dia: date, i: Interpretacao) -> None:
        servico = self._servico(t, i)
        if not servico:
            self._fluxo_marcar(t, i, acao=t.conversa.acao or "marcar")
            return
        desejado = datetime.combine(dia, i.hora, self.config.tz)
        livres = self._livres_no_dia(servico, dia, self._remarcando(t))
        if desejado in livres:
            self._pedir_confirmacao(t, desejado)
        else:
            self._oferecer(
                t,
                servico,
                dia,
                perto_de=desejado,
                prefixo=f"{fmt_hora(desejado)} não está disponível. ",
            )
            if not t.conversa.opcoes:
                self._oferecer(t, servico, dia + timedelta(days=1), procurar_dias=True)

    def _pedir_confirmacao(self, t: Turno, inicio: datetime, prefixo: str = "") -> None:
        c = t.conversa
        servico = self.config.servico(c.servico_id or "")
        c.escolhido = inicio.isoformat()
        if c.acao != "remarcar" and not (t.pelo_dono or t.nome_salvo or c.nome_dispensado):
            c.estado, c.falhas = "pedindo_nome", 0
            t.dizer(
                "Para deixar o horário reservado no seu nome, como você se chama? "
                "(Só o nome, por favor.)"
            )
            return
        c.estado = "confirmando"
        verbo = "remarcar para" if c.acao == "remarcar" else "marcar"
        nome = servico.nome if servico else "o serviço"
        para = f" para {t.cliente_nome}" if t.pelo_dono else ""
        t.dizer(
            f"{prefixo}Posso {verbo} {nome}{para} em {fmt_quando(inicio)}? "
            "Responda SIM para confirmar."
        )

    # ------------------------------------------------------------------ nome (spec 010)
    def _receber_nome(self, t: Turno) -> None:
        c = t.conversa
        texto = t.msg.texto
        if re.search(r"\b(atendente|humano|pessoa)\b", normalizar(texto)):
            t.dizer("Certo! Vou chamar o responsável do salão. Ele te responde por aqui em breve.")
            self.passar_para_humano(c, "cliente pediu para falar com uma pessoa", t.cliente_nome)
            return
        if desistiu(texto):
            c.reiniciar()
            t.dizer("Tudo bem, não marquei nada. Se quiser outro horário, é só chamar.")
            return
        if not c.escolhido:
            c.reiniciar()
            t.dizer("Vamos recomeçar: qual serviço e qual dia você quer?")
            return
        inicio = datetime.fromisoformat(c.escolhido)
        nome = extrair_nome(texto)
        if nome:
            self.repo.salvar_nome_cliente(t.cliente_tel, nome)
            t.cliente_nome, t.nome_salvo = nome, True
            self._pedir_confirmacao(t, inicio, prefixo=f"Obrigado, {nome}! ")
            return
        c.falhas += 1
        if c.falhas < 2:
            t.dizer('Não entendi o nome. Pode me dizer só o seu nome? Por exemplo: "Ana Souza".')
            return
        c.falhas, c.nome_dispensado = 0, True
        perfil = t.msg.nome_perfil
        self._pedir_confirmacao(
            t, inicio, prefixo=f"Sem problema, vou usar o nome {perfil}. " if perfil else ""
        )

    # ------------------------------------------------------------------ dúvidas (spec 011)
    @staticmethod
    def _valor(s: Servico) -> str:
        if s.preco is None:
            return "sob consulta"
        reais = f"{s.preco:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{'a partir de ' if s.preco_a_partir else ''}R$ {reais}"

    def _ficha(self, s: Servico) -> str:
        linhas = [s.nome + (f": {s.descricao}" if s.descricao else "")]
        linhas.append(f"Duração: cerca de {s.duracao_min} min")
        linhas.append(f"Valor: {self._valor(s)}")
        if s.observacoes:
            linhas.append(s.observacoes)
        return "\n".join(linhas)

    def _responder_duvida(self, t: Turno, i: Interpretacao) -> None:
        c = t.conversa
        c.falhas = 0
        livre = c.estado == "livre"
        faq = self.config.pergunta(i.pergunta) if i.pergunta else None
        servico = self.config.servico(i.servico) if i.servico else None
        if not (faq or servico or i.fora_da_lista or i.pergunta == LISTA_SERVICOS):
            servico = self.config.servico(c.servico_id or "")
        if faq:
            t.dizer(faq.resposta)
        elif servico:
            if livre:
                c.servico_id = servico.id
                t.dizer(self._ficha(servico) + "\nQuer marcar? É só me dizer o dia.")
            else:
                t.dizer(self._ficha(servico))
        elif i.fora_da_lista:
            if t.pelo_dono:
                t.dizer("Esse procedimento não está cadastrado nos serviços.")
                return
            t.dizer(
                "Sobre esse procedimento eu prefiro que o responsável do salão te responda. "
                "Vou chamá-lo, e ele te responde por aqui em breve."
            )
            self.passar_para_humano(c, "dúvida sobre procedimento não cadastrado", t.cliente_nome)
            return
        else:
            lista = "\n".join(
                f"- {s.nome}: cerca de {s.duracao_min} min, {self._valor(s)}"
                for s in self.config.servicos
            )
            t.dizer(f"Nossos serviços:\n{lista}\nQuer marcar algum? É só me dizer qual e o dia.")
        if c.estado == "escolhendo_horario" and c.opcoes:
            t.dizer("Para continuar, responda com o número da opção de horário.")
        elif c.estado == "confirmando":
            t.dizer("Seu horário ainda não está confirmado: responda SIM para confirmar.")

    # ------------------------------------------------------------------ executar
    def _executar_pendente(self, t: Turno) -> None:
        c = t.conversa
        if c.acao == "cancelar" and c.alvo_evento:
            ag = self.cal.obter(c.alvo_evento)
            self.cal.cancelar(c.alvo_evento)
            self.repo.registrar_auditoria(
                "cancelou",
                {"evento": c.alvo_evento, "cliente": t.cliente_tel, "pelo_dono": t.pelo_dono},
            )
            quando = f" de {fmt_quando(ag.inicio)}" if ag else ""
            t.dizer(f"Pronto, cancelei o horário{quando}. Se quiser marcar outro, é só chamar.")
            c.reiniciar()
            return
        if c.acao == "lembrete" and c.alvo_evento:
            self.cal.atualizar(c.alvo_evento, {"status": "confirmado_cliente"})
            t.dizer("Obrigado por confirmar! Te esperamos.")
            c.reiniciar()
            return
        if not c.escolhido or not c.servico_id:
            t.dizer("Não tenho nada pendente para confirmar. Quer marcar um horário?")
            c.reiniciar()
            return
        servico = self.config.servico(c.servico_id)
        if servico is None:
            c.reiniciar()
            t.dizer("Esse serviço não está mais disponível. Quer escolher outro?")
            return
        inicio = datetime.fromisoformat(c.escolhido)
        fim = inicio + timedelta(minutes=servico.duracao_min)
        with _trava_agenda:
            ocupacoes = ocupacoes_de(self.config, self.cal.sobrepostos(inicio, fim))
            if c.acao == "remarcar" and c.alvo_evento:
                ocupacoes = [o for o in ocupacoes if o.id_evento != c.alvo_evento]
            if not cabe(inicio, fim, servico.max_simultaneos, ocupacoes) or (
                inicio < self.relogio.agora()
            ):
                c.escolhido = None
                self._oferecer(
                    t,
                    servico,
                    inicio.date(),
                    perto_de=inicio,
                    prefixo="Esse horário acabou de ser ocupado. ",
                )
                return
            if c.acao == "remarcar" and c.alvo_evento:
                ag = self.cal.mover(c.alvo_evento, inicio, fim)
                acao_log, texto = "remarcou", "remarcado"
            else:
                ag = self.cal.criar(
                    NovoAgendamento(
                        inicio=inicio,
                        fim=fim,
                        telefone=t.cliente_tel,
                        nome_cliente=t.cliente_nome,
                        servico=servico,
                    )
                )
                acao_log, texto = "marcou", "marcado"
        self.repo.registrar_auditoria(
            acao_log,
            {
                "evento": ag.id_evento,
                "cliente": t.cliente_tel,
                "inicio": inicio.isoformat(),
                "pelo_dono": t.pelo_dono,
            },
        )
        t.dizer(
            f"Pronto! {servico.nome} {texto} para {fmt_quando(inicio)}. "
            "Você vai receber um lembrete um dia antes."
        )
        if t.pelo_dono and t.cliente_tel.isdigit():
            self.canal.enviar_texto(
                t.cliente_tel,
                f"Olá, {t.cliente_nome}! Seu horário de "
                f"{servico.nome} no {self.config.nome} está {texto} para "
                f"{fmt_quando(inicio)}.",
            )
        c.reiniciar()
        if t.pelo_dono:
            c.procuracao_telefone = c.procuracao_nome = None

    # ------------------------------------------------------------------ remarcar/cancelar
    def _proximo_agendamento(self, t: Turno) -> Agendamento | None:
        futuros = self.cal.agendamentos_do_cliente(t.cliente_tel, self.relogio.agora())
        c = t.conversa
        if c.alvo_evento:
            alvo = next((a for a in futuros if a.id_evento == c.alvo_evento), None)
            if alvo:
                return alvo
        return futuros[0] if futuros else None

    def _fluxo_remarcar(self, t: Turno, i: Interpretacao) -> None:
        c = t.conversa
        ag = self._proximo_agendamento(t)
        if not ag:
            t.dizer("Não encontrei nenhum horário marcado. Quer marcar um novo?")
            c.reiniciar()
            return
        c.alvo_evento = ag.id_evento
        c.servico_id = ag.servico_id or c.servico_id
        if not (i.data or i.hora):
            c.acao = "remarcar"
            c.estado = "livre"
            t.dizer(f"Seu horário atual é {fmt_quando(ag.inicio)}. Para qual dia quer mudar?")
            return
        self._fluxo_marcar(t, i, acao="remarcar")

    def _fluxo_cancelar(self, t: Turno) -> None:
        c = t.conversa
        ag = self._proximo_agendamento(t)
        if not ag:
            t.dizer("Não encontrei nenhum horário marcado para cancelar.")
            c.reiniciar()
            return
        limite = timedelta(hours=self.config.antecedencia_cancelamento_horas)
        if ag.inicio - self.relogio.agora() < limite and not t.pelo_dono:
            t.dizer(
                "Como falta pouco para o horário, vou chamar o responsável do salão "
                "para combinar com você."
            )
            self.passar_para_humano(c, "cancelamento em cima da hora", t.cliente_nome)
            return
        c.acao, c.alvo_evento, c.estado = "cancelar", ag.id_evento, "confirmando"
        t.dizer(
            f"Quer mesmo cancelar o horário de {fmt_quando(ag.inicio)}? "
            "Responda SIM para confirmar."
        )

    def _consultar(self, t: Turno) -> None:
        futuros = self.cal.agendamentos_do_cliente(t.cliente_tel, self.relogio.agora())
        t.conversa.falhas = 0
        if not futuros:
            t.dizer("Você não tem horários marcados. Quer marcar um?")
            return
        linhas = []
        for a in futuros:
            s = self.config.servico(a.servico_id)
            linhas.append(f"- {s.nome if s else 'Horário'}: {fmt_quando(a.inicio)}")
        t.dizer("Seus horários:\n" + "\n".join(linhas))
