"""Máquina de estados do agente de conversa (specs 003, 004, 005, 006 e 010 a 017)."""

from __future__ import annotations

import logging
import random
import re
import threading
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from .. import encomendas, pacotes, retoque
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
    Cortesia,
    data_por_extenso,
    desistiu,
    extrair_nome,
    normalizar,
    reais,
    remover_dados_pessoais,
    saudacao_do_horario,
    sem_emojis,
    separar_cortesia,
)

log = logging.getLogger(__name__)

EXPIRA_CONVERSA = timedelta(hours=2)
EXPIRA_HUMANO = timedelta(hours=12)
JANELA_24H = timedelta(hours=23, minutes=50)  # com folga para o envio
MAX_OPCOES = 3
DIAS_BUSCA = 14
trava_agenda = threading.Lock()

# Tipos de mensagem do WhatsApp que não são texto (spec 003)
NOMES_MIDIA = {
    "audio": "áudio",
    "image": "foto",
    "video": "vídeo",
    "document": "documento",
    "location": "localização",
    "contacts": "contato",
}
ARQUIVOS = ("image", "video", "document")  # vão sempre para o dono (spec 013)
MAX_MIDIAS = 20
IGNORADOS = ("reaction", "sticker")  # reações e figurinhas não pedem resposta

AJUDA_DONO = (
    "Comandos do dono:\n"
    "#painel — link para abrir o painel do salão\n"
    "#agenda — horários de hoje e amanhã\n"
    "#assumir <telefone> — você assume a conversa\n"
    "#devolver <telefone> — devolve a conversa ao agente\n"
    "#responder <telefone>: <texto> — responde ao cliente\n"
    "#marcar <telefone> <nome>: <pedido> — marca para um cliente (continue a conversa aqui)\n"
    "#servicos — lista serviços, duração e atendimentos simultâneos\n"
    "#simultaneo <serviço> <número> — clientes ao mesmo tempo (1 = um por vez)\n"
    "#apagar <telefone> — apaga os dados de um cliente que pediu\n"
    "#ajuda — esta lista"
)


# Textos aprovados na spec 012. O agente sorteia um; a IA nunca escreve a resposta.
AJUDAR = [
    "Como posso te ajudar hoje?",
    "No que posso te ajudar?",
    "Me conta: como posso te ajudar?",
]
AGRADECER = [
    "Eu que agradeço! 💇‍♀️ Precisando, é só chamar 😊",
    "Imagina! 😊 Qualquer coisa, estou por aqui.",
    "Por nada! 💛 Precisando, é só chamar.",
]
DESPEDIR = [
    "Até logo! 👋 Tenha um ótimo dia!",
    "Até mais! 😊 Qualquer coisa, estou por aqui.",
    "Tchau, tchau! 👋 Foi um prazer te atender.",
]
FORA_DE_ASSUNTO = [
    "Sobre isso eu não consigo ajudar 😅 Cuido dos horários e serviços do salão. "
    "Quer marcar ou tirar alguma dúvida?",
    "Esse assunto foge do que eu sei 😅 Posso te ajudar com os horários e serviços do salão. "
    "Quer ver algum?",
]
TE_ESPERAMOS = ["Te esperamos! 💛", "Até lá! 😊", "Vai ser um prazer te receber! 💛"]
CHAMAR_PESSOA = (
    "Para te atender melhor, vou chamar o responsável pelo salão. Ele te responde por aqui."
)
MOTIVOS_PESSOA = {
    "opiniao": "a cliente pediu uma opinião ou recomendação",
    "reclamacao": "a cliente fez uma reclamação",
    "saude": "a cliente relatou ou perguntou algo sobre saúde",
    "desconto": "a cliente pediu desconto",
    "pagamento": "a cliente falou de um pagamento: confira e responda",
    "exclusao": "a cliente pediu para apagar os dados dela (use #apagar <telefone>)",
}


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
    retomada: bool = False  # refazendo uma tentativa interrompida (spec 012)
    resumo: str = ""  # o que o dono lê no aviso
    nova: bool = False  # primeira mensagem da conversa
    com_arquivo: bool = False  # mandou foto ou documento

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
        modelo_aviso: str = "",
        url_painel: str = "",
    ) -> None:
        self.config = config
        self.cal = calendario
        self.canal = canal
        self.repo = repositorio
        self.interp = interpretador
        self.relogio = relogio
        self.transcritor = transcritor or TranscritorDesligado()
        self.confianca_minima = confianca_minima
        self.url_painel = url_painel  # vazio: sem painel (simulador e testes)
        self.modelo_aviso = modelo_aviso  # vazio: avisos ao dono sempre em texto

    # ------------------------------------------------------------------ entrada
    def processar(self, msg: MensagemRecebida) -> None:
        self.processar_lote([msg])

    def processar_lote(self, msgs: list[MensagemRecebida], retomada: bool = False) -> None:
        """Trata juntas as mensagens que um contato mandou em sequência (spec 012)."""
        comuns = []
        for msg in msgs:
            if self._comando_do_dono(msg):
                from ..atendimento import executar_comando_dono

                executar_comando_dono(self, msg.texto)
            elif msg.tipo not in IGNORADOS:
                comuns.append(msg)
        if comuns:
            self._atender(comuns, retomada)

    def _comando_do_dono(self, msg: MensagemRecebida) -> bool:
        dono = self.config.telefone_dono
        return bool(dono and msg.contato == dono and msg.texto.startswith("#"))

    def _atender(self, msgs: list[MensagemRecebida], retomada: bool) -> None:
        dono = self.config.telefone_dono
        contato = msgs[0].contato
        problemas = [(self._preparar_texto(m), m) for m in msgs]
        conversa = self._carregar_conversa(contato)
        nova = conversa.atualizada_em is None
        parou, vazias = False, []
        for m in msgs if contato != dono else []:
            pediu, resto = retoque.separar_parar(m.texto)
            parou = parou or pediu
            if pediu and conversa.estado != "com_humano":  # o dono recebe a mensagem inteira
                m.texto = resto
                vazias += [] if resto else [m]
        if parou:
            retoque.guardar_escolha(self, contato, aceita=False)
            self.canal.enviar_texto(contato, retoque.PAROU)
            if conversa.acao in ("convites", "convite"):
                conversa.acao = conversa.servico_id = None
            problemas = [(p, m) for p, m in problemas if m not in vazias]
            msgs = [m for _, m in problemas]
            if not msgs:
                self._salvar(conversa)
                return
        if conversa.estado == "com_humano":
            self._salvar(conversa)
            if dono and contato != dono:
                for m in msgs:
                    self._repassar_ao_dono(m)
            return

        if contato != dono:
            retoque.abrir_convite(self, conversa)
        if dono and contato != dono:
            novas = [self._referencia(m) for m in msgs if self._tem_arquivo(m)]
            conversa.midias = (conversa.midias + novas)[-MAX_MIDIAS:]
        msg = msgs[0]
        if len(msgs) > 1:
            texto = "\n".join(m.texto for m in msgs if m.texto)
            msg = replace(msgs[-1], texto=texto, tipo="text")
        pelo_dono = bool(dono and contato == dono and conversa.procuracao_telefone)
        nome_salvo = None if pelo_dono else self.repo.obter_nome_cliente(contato)
        turno = Turno(
            msg=msg,
            conversa=conversa,
            cliente_tel=conversa.procuracao_telefone if pelo_dono else contato,
            cliente_nome=(conversa.procuracao_nome if pelo_dono else nome_salvo or msg.nome_perfil)
            or "Cliente",
            pelo_dono=pelo_dono,
            respostas=[],
            nome_salvo=bool(nome_salvo),
            de_audio=any(m.tipo == "audio" for m in msgs),
            retomada=retomada,
            resumo="\n".join(self._resumo(m) for m in msgs),
            nova=nova,
            com_arquivo=any(m.tipo in ("image", "document") for m in msgs),
        )
        problema = next(((p, m) for p, m in problemas if p or not m.texto), None)
        if problema:
            self._nao_deu_para_entender(turno, problema[0] or "mensagem sem texto", problema[1])
        elif conversa.estado == "pedindo_nome" and not pelo_dono:
            self._receber_nome(turno)  # o nome não passa pelo modelo de IA (spec 010)
        else:
            self._conversar(turno)
        if conversa.estado != "com_humano":
            # O agente seguiu sozinho: o dono recebe as fotos só para saber, sem os áudios.
            for ref in [r for r in conversa.midias if r["tipo"] in ARQUIVOS]:
                conversa.midias.remove(ref)
                legenda = f"{ref['legenda']}\nSó para você saber: o agente está atendendo."
                self._encaminhar({**ref, "legenda": legenda})
        self._salvar(conversa)
        for r in turno.respostas:
            self.canal.enviar_texto(contato, r)

    def _conversar(self, t: Turno) -> None:
        c = t.conversa
        cortesia = separar_cortesia(t.msg.texto)
        if not cortesia.resto:
            if pacotes.parece_comprovante(self, t):
                self._decidir(t, Interpretacao("precisa_de_pessoa", motivo="pagamento"))
            else:
                self._responder_cortesia(t, cortesia)
            return
        contexto = Contexto(
            hoje=self.relogio.agora().date(),
            estado="confirmando" if c.acao in ("convites", "convite") else c.estado,
            servicos=self.config.servicos,
            qtd_opcoes=len(c.opcoes),
            perguntas=self.config.perguntas_frequentes,
            produtos=[p for p in self.config.produtos if p.ativo],
        )
        nomes = [n for n in (t.msg.nome_perfil, t.cliente_nome) if n and n != "Cliente"]
        interp = self.interp.interpretar(remover_dados_pessoais(cortesia.resto, nomes), contexto)
        cortesias = ("saudacao", "agradecimento", "despedida")
        sem_pedido = interp.intencao in (*cortesias, "outro", "confirmar")
        if sem_pedido and pacotes.parece_comprovante(self, t):
            interp = Interpretacao("precisa_de_pessoa", motivo="pagamento")
        if interp.intencao not in cortesias:
            c.despediu = False
        self._decidir(t, interp)
        if cortesia.cumprimento and t.respostas and interp.intencao not in cortesias:
            serio = c.estado == "com_humano" or c.falhas > 0
            t.respostas[0] = f"{self._cumprimento(t, cortesia, serio)} {t.respostas[0]}"

    # ------------------------------------------------------------------ espera (spec 012)
    def urgente(self, msg: MensagemRecebida) -> bool:
        """Comandos do dono e conversas com humano não esperam."""
        if self._comando_do_dono(msg):
            return True
        c = self._carregar_conversa(msg.contato)
        return c.estado == "com_humano" or bool(
            msg.contato == self.config.telefone_dono and c.procuracao_telefone
        )

    def primeira_mensagem(self, contato: str) -> bool:
        return self._carregar_conversa(contato).atualizada_em is None

    def vai_responder(self, contato: str, textos: list[str]) -> bool:
        """False quando o agente fica calado: não mostrar "digitando..." à toa."""
        c = self._carregar_conversa(contato)
        if c.estado == "com_humano":
            return False
        if not all(textos):  # áudio ou mídia
            return True
        cortesia = separar_cortesia("\n".join(textos))
        return bool(cortesia.resto) or not self._encerrada(c, cortesia)

    # ------------------------------------------------------------------ cortesia (spec 012)
    def _cumprimento(self, t: Turno, cortesia: Cortesia, serio: bool = False) -> str:
        ola, emoji = "Olá", "😊"
        if cortesia.cumprimento == "periodo":
            ola, emoji = saudacao_do_horario(self.relogio.agora().hour)
        nome = f", {t.cliente_nome.split()[0]}" if t.nome_salvo else ""
        return f"{ola}{nome}!" + ("" if serio else f" {emoji}")

    def _pendencia(self, c: Conversa) -> str:
        if texto := encomendas.pendencia(c):
            return texto
        if c.estado == "escolhendo_horario" and c.opcoes:
            return "Para continuar, responda com o número da opção de horário."
        if c.estado != "confirmando":
            return ""
        if c.acao == "cancelar":
            return "O cancelamento ainda não está confirmado: responda SIM para cancelar."
        if c.acao == "lembrete":
            return "Você confirma o horário? Responda SIM ou NÃO."
        return "Seu horário ainda não está confirmado: responda SIM para confirmar."

    def _encerrada(self, c: Conversa, cortesia: Cortesia) -> bool:
        """A conversa acabou e a mensagem não pede resposta (ex.: "👍" depois do obrigada)."""
        if self._pendencia(c):
            return False
        if cortesia.so_emoji:
            return c.despediu or c.atualizada_em is not None
        return c.despediu and (cortesia.agradecimento or cortesia.despedida)

    def _responder_cortesia(self, t: Turno, cortesia: Cortesia) -> None:
        c = t.conversa
        pendencia = self._pendencia(c)
        if self._encerrada(c, cortesia):
            return
        if cortesia.so_emoji and pendencia:
            t.dizer(pendencia)  # emoji não vale como SIM
        elif cortesia.agradecimento or cortesia.despedida:
            if pendencia:
                inicio = "Imagina! 😊" if cortesia.agradecimento else "Até logo! 👋"
                if c.acao in ("marcar", "remarcar") and c.estado == "confirmando":
                    pendencia = "Só falta confirmar seu horário: responda SIM para eu reservar."
                t.dizer(f"{inicio} {pendencia}")
            else:
                t.dizer(random.choice(AGRADECER if cortesia.agradecimento else DESPEDIR))
                c.despediu = True
        else:
            c.despediu = False
            t.dizer(
                f"{self._cumprimento(t, cortesia)} Sou o assistente virtual do "
                f"{self.config.nome}. {pendencia or random.choice(AJUDAR)}"
            )

    # ------------------------------------------------------------------ aviso ao dono
    def _avisar_dono(self, texto: str, nome: str, contato: str, motivo: str) -> None:
        """Fora das 24 horas desde a última mensagem do dono, a Meta só aceita modelos."""
        dono = self.config.telefone_dono
        if self._janela_aberta():
            self.canal.enviar_texto(dono, texto)
            return
        if any(p["contato"] == contato for p in self.repo.midias_pendentes()):
            motivo = f"{motivo[:240]} (responda esta mensagem para receber os arquivos)"
        parametros = [re.sub(r"\s+", " ", p).strip()[:300] or "-" for p in (nome, contato, motivo)]
        self.canal.enviar_aviso(dono, self.modelo_aviso, parametros, texto)

    def _janela_aberta(self) -> bool:
        if not self.modelo_aviso:
            return True
        ultima = self.repo.obter_ultima_mensagem(self.config.telefone_dono)
        return bool(ultima and self.relogio.agora() - datetime.fromisoformat(ultima) < JANELA_24H)

    # ------------------------------------------------------------------ arquivos ao dono (spec 013)
    @staticmethod
    def _tem_arquivo(msg: MensagemRecebida) -> bool:
        return bool(msg.midia_id) and msg.tipo in (*ARQUIVOS, "audio")

    def _referencia(self, msg: MensagemRecebida) -> dict[str, str]:
        nome = self.repo.obter_nome_cliente(msg.contato) or msg.nome_perfil or "cliente"
        return {
            "id": msg.id,
            "contato": msg.contato,
            "nome": nome,
            "tipo": msg.tipo,
            "midia_id": msg.midia_id,
            "arquivo": msg.arquivo,
            "legenda": f"[{nome} {msg.contato}] {self._resumo(msg)}",
            "em": self.relogio.agora().isoformat(),
        }

    def _encaminhar(self, ref: dict[str, str]) -> None:
        """Fora das 24 horas a Meta não aceita arquivos: ficam pendentes até o dono escrever."""
        if self._janela_aberta():
            self.enviar_arquivo(ref)
        else:
            self.repo.guardar_midia_pendente(ref)

    def enviar_arquivo(self, ref: dict[str, str]) -> None:
        dono = self.config.telefone_dono
        if ref["tipo"] == "audio":  # áudio não tem legenda no WhatsApp
            self.canal.enviar_texto(dono, ref["legenda"])
        self.canal.encaminhar_midia(dono, ref)

    def _repassar_ao_dono(self, msg: MensagemRecebida) -> None:
        """Conversa com humano: cada mensagem da cliente vai para o dono na hora."""
        ref = self._referencia(msg)
        if self._tem_arquivo(msg):
            self._encaminhar(ref)
            if self._janela_aberta():
                return  # a legenda já traz o nome, o telefone e o texto
        self._avisar_dono(
            ref["legenda"], ref["nome"], msg.contato, f"nova mensagem: {self._resumo(msg)}"
        )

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
        if msg.tipo == "audio" and not msg.texto:
            return f"{rotulo} não consegui transcrever"
        return " ".join(p for p in (rotulo, msg.texto, msg.detalhe) if p)

    def _nao_deu_para_entender(self, t: Turno, motivo: str, msg: MensagemRecebida) -> None:
        """Áudio ou mídia que o agente não consegue tratar: nunca pede para escrever."""
        nome_midia = self._nome_midia(msg)
        if t.pelo_dono or t.msg.contato == self.config.telefone_dono:
            t.dizer(f"Não consegui seguir: {motivo}.")
            return
        artigo = "sua" if nome_midia in ("foto", "localização", "mensagem") else "seu"
        t.dizer(
            f"Recebi {artigo} {nome_midia}! Vou chamar o responsável do salão para te "
            "responder por aqui em breve."
        )
        self.passar_para_humano(t.conversa, motivo, t.cliente_nome, detalhe=t.resumo)

    # ------------------------------------------------------------------ estado
    def _carregar_conversa(self, contato: str) -> Conversa:
        conversa = self.repo.obter_conversa(contato) or Conversa(contato=contato)
        if conversa.atualizada_em:
            parada = self.relogio.agora() - datetime.fromisoformat(conversa.atualizada_em)
            if conversa.estado == "com_humano" and parada > EXPIRA_HUMANO:
                conversa.reiniciar()
                conversa.midias = []
            elif conversa.estado != "com_humano" and parada > self._validade(conversa):
                conversa.reiniciar()
                conversa.procuracao_telefone = conversa.procuracao_nome = None
                conversa.midias = []
        return conversa

    def _validade(self, conversa: Conversa) -> timedelta:
        """A cliente pode responder ao lembrete até a hora marcada, não só nas 2 horas seguintes."""
        if conversa.estado == "confirmando" and conversa.acao == "lembrete":
            return timedelta(hours=self.config.horas_lembrete)
        if conversa.acao in ("convites", "convite"):
            return timedelta(hours=24)
        return EXPIRA_CONVERSA

    def _salvar(self, conversa: Conversa) -> None:
        conversa.atualizada_em = self.relogio.agora().isoformat()
        self.repo.salvar_conversa(conversa)

    def passar_para_humano(
        self, conversa: Conversa, motivo: str, nome: str = "", detalhe: str = ""
    ) -> None:
        midias = conversa.midias
        conversa.reiniciar()
        conversa.midias = []
        conversa.estado = "com_humano"
        conversa.motivo_humano = motivo
        conversa.humano_desde = self.relogio.agora().isoformat()
        self._salvar(conversa)
        self.repo.registrar_auditoria(
            "passou_para_humano", {"contato": conversa.contato, "motivo": motivo}
        )
        dono = self.config.telefone_dono
        if dono and dono != conversa.contato:
            aberta = self._janela_aberta()
            if not aberta:  # antes do aviso, que diz se há arquivos esperando
                for ref in midias:
                    self._encaminhar(ref)
            self._avisar_dono(
                f"Conversa com {nome or 'cliente'} ({conversa.contato}) passou para você. "
                f"Motivo: {motivo}.\n"
                + (f"Mensagem: {detalhe}\n" if detalhe else "")
                + f"Responda com: #responder {conversa.contato}: <texto>\n"
                f"Para devolver ao agente: #devolver {conversa.contato}",
                nome or "cliente",
                conversa.contato,
                f"{motivo}. {detalhe}" if detalhe else motivo,
            )
            if aberta:
                for ref in midias:
                    self._encaminhar(ref)

    # ------------------------------------------------------------------ decisão
    def _decidir(self, t: Turno, i: Interpretacao) -> None:
        c = t.conversa
        if retoque.responder(self, t, i):
            return
        if i.intencao not in ("falar_com_humano", "precisa_de_pessoa"):
            if encomendas.responder(self, t, i) or encomendas.atender(self, t, i):
                return
        if i.intencao == "falar_com_humano":
            if t.pelo_dono:
                t.dizer("Você já é o responsável. Use #ajuda para ver os comandos.")
                return
            t.dizer("Certo! Vou chamar o responsável do salão. Ele te responde por aqui em breve.")
            self.passar_para_humano(c, "cliente pediu para falar com uma pessoa", t.cliente_nome)
            t.conversa = c
            return

        if i.intencao == "precisa_de_pessoa":
            if t.pelo_dono:
                t.dizer("Isso é com você. Use #ajuda para ver os comandos.")
                return
            motivo = MOTIVOS_PESSOA.get(i.motivo or "", "a cliente precisa de uma pessoa")
            t.dizer(CHAMAR_PESSOA)
            self.passar_para_humano(c, motivo, t.cliente_nome, detalhe=t.resumo)
            return

        if i.intencao == "fora_de_assunto":
            c.fora_assunto += 1
            if c.fora_assunto >= 2 and not t.pelo_dono:
                t.dizer(CHAMAR_PESSOA)
                self.passar_para_humano(
                    c, "a cliente insistiu em assunto fora do salão", t.cliente_nome, t.resumo
                )
                return
            t.dizer(random.choice(FORA_DE_ASSUNTO))
            return

        if i.intencao == "identidade":
            t.dizer(
                f"Sou o assistente virtual do {self.config.nome} 🤖 Cuido dos horários e das "
                "dúvidas sobre os serviços. Se preferir, chamo uma pessoa: é só me pedir."
            )
            if pendencia := self._pendencia(c):
                t.dizer(pendencia)
            return

        if i.intencao in ("saudacao", "agradecimento", "despedida"):
            c.falhas = 0
            self._responder_cortesia(
                t,
                Cortesia(
                    cumprimento="simples" if i.intencao == "saudacao" else None,
                    agradecimento=i.intencao == "agradecimento",
                    despedida=i.intencao == "despedida",
                ),
            )
            return

        if i.intencao == "consultar_pacote":
            pacotes.consultar(self, t)
            if pendencia := self._pendencia(c):
                t.dizer(pendencia)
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
        elif i.intencao == "negar":
            c.falhas = 0
            if c.estado == "escolhendo_horario":
                t.dizer("Sem problema! Me diga outro dia ou horário que eu procuro para você.")
            else:
                t.dizer("Tudo bem! 😊 Precisando, é só chamar.")
                c.despediu = True
        elif i.intencao == "confirmar":
            if pacotes.lembrada_ha_pouco(self, t.cliente_tel):
                t.dizer("Combinado! 😊")
            else:
                t.dizer("Não tenho nada pendente para confirmar. Quer marcar um horário?")
        elif t.de_audio and not t.pelo_dono:
            # Áudio transcrito que o agente não entendeu: o dono assume na hora (spec 003)
            t.dizer(
                "Recebi seu áudio! Vou chamar o responsável do salão para te responder "
                "por aqui em breve."
            )
            self.passar_para_humano(
                c, "o agente não entendeu o áudio", t.cliente_nome, detalhe=t.resumo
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
        linhas = texto.splitlines() or [texto]
        if re.search(r"\b(atendente|humano|pessoa)\b", normalizar(texto)):
            t.dizer("Certo! Vou chamar o responsável do salão. Ele te responde por aqui em breve.")
            self.passar_para_humano(c, "cliente pediu para falar com uma pessoa", t.cliente_nome)
            return
        if any(desistiu(linha) for linha in linhas):
            c.reiniciar()
            t.dizer("Tudo bem, não marquei nada. Se quiser outro horário, é só chamar.")
            return
        if not c.escolhido:
            c.reiniciar()
            t.dizer("Vamos recomeçar: qual serviço e qual dia você quer?")
            return
        inicio = datetime.fromisoformat(c.escolhido)
        # "Oi" / "Ana 😊" / "obrigada": o nome pode vir junto com cortesias, em qualquer linha
        candidatos = (extrair_nome(sem_emojis(separar_cortesia(x).resto)) for x in linhas)
        nome = next((n for n in candidatos if n), None)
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
        return f"{'a partir de ' if s.preco_a_partir else ''}{reais(s.preco)}"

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
        if pendencia := self._pendencia(c):
            t.dizer(pendencia)

    # ------------------------------------------------------------------ executar
    def _executar_pendente(self, t: Turno) -> None:
        c = t.conversa
        if c.acao == "cancelar" and c.alvo_evento:
            ag = self.cal.obter(c.alvo_evento)
            if ag:  # já não existe quando a tentativa anterior foi interrompida
                self.cal.cancelar(c.alvo_evento)
            self.repo.registrar_auditoria(
                "cancelou",
                {"evento": c.alvo_evento, "cliente": t.cliente_tel, "pelo_dono": t.pelo_dono},
            )
            quando = f" de {fmt_quando(ag.inicio)}" if ag else ""
            t.dizer(f"Pronto, cancelei o horário{quando}. Se quiser marcar outro, é só chamar 😊")
            c.reiniciar()
            return
        if (
            c.acao in ("lembrete", "remarcar")
            and c.alvo_evento
            and not self.cal.obter(c.alvo_evento)
        ):
            # O dono cancelou pelo painel ou pelo Google enquanto a cliente respondia.
            c.reiniciar()
            t.dizer("Esse horário não está mais na agenda. Quer marcar outro?")
            return
        if c.acao == "lembrete" and c.alvo_evento:
            self.cal.atualizar(c.alvo_evento, {"status": "confirmado_cliente"})
            t.dizer(f"Obrigado por confirmar! {random.choice(TE_ESPERAMOS)}")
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
        with trava_agenda:
            sobrepostos = self.cal.sobrepostos(inicio, fim)
            ocupacoes = ocupacoes_de(self.config, sobrepostos)
            feito = self._ja_marcado(t, sobrepostos, inicio) if t.retomada else None
            if c.acao == "remarcar" and c.alvo_evento:
                ocupacoes = [o for o in ocupacoes if o.id_evento != c.alvo_evento]
            if not feito and (
                not cabe(inicio, fim, servico.max_simultaneos, ocupacoes)
                or inicio < self.relogio.agora()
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
                ag = feito or self.cal.criar(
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
        convites = ""
        if acao_log == "marcou":
            retoque.registrar_marcacao(self, t.cliente_tel)
            convites = retoque.pergunta_apos_marcar(self, t)
        t.dizer(
            f"Prontinho! ✅ {servico.nome} {texto} para {fmt_quando(inicio)}. "
            f"Você vai receber um lembrete um dia antes. {random.choice(TE_ESPERAMOS)}{convites}"
        )
        if t.pelo_dono and t.cliente_tel.isdigit():
            self.canal.enviar_texto(
                t.cliente_tel,
                f"Olá, {t.cliente_nome}! Seu horário de "
                f"{servico.nome} no {self.config.nome} está {texto} para "
                f"{fmt_quando(inicio)}.",
            )
        c.reiniciar()
        if convites:
            c.acao = "convites"
        if t.pelo_dono:
            c.procuracao_telefone = c.procuracao_nome = None

    @staticmethod
    def _ja_marcado(t: Turno, eventos: list[Agendamento], inicio: datetime) -> Agendamento | None:
        """Evento criado por uma tentativa interrompida desta mesma confirmação."""
        return next(
            (
                e
                for e in eventos
                if e.criado_pelo_agente
                and e.telefone == t.cliente_tel
                and e.servico_id == t.conversa.servico_id
                and e.inicio == inicio
            ),
            None,
        )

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
