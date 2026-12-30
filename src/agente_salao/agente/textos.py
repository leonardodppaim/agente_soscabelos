"""Utilidades de texto: normalização, datas relativas e remoção de dados pessoais."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, time, timedelta

DIAS_SEMANA = {
    "segunda": 0,
    "terca": 1,
    "quarta": 2,
    "quinta": 3,
    "sexta": 4,
    "sabado": 5,
    "domingo": 6,
}
NOMES_DIAS = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
]
NOMES_MESES = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sem_acento if unicodedata.category(c) != "Mn")


def remover_dados_pessoais(texto: str, nomes: list[str] | None = None) -> str:
    """Tira telefones, e-mails e nomes conhecidos antes de mandar o texto ao modelo de IA."""
    limpo = re.sub(r"\+?\d[\d\s().-]{7,}\d", "[telefone]", texto)
    limpo = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", limpo)
    for nome in nomes or []:
        for parte in nome.split():
            if len(parte) >= 3:
                limpo = re.sub(rf"\b{re.escape(parte)}\b", "[nome]", limpo, flags=re.IGNORECASE)
    return limpo


_PREFIXOS_NOME = re.compile(
    r"^(?:(?:oi|ola|olá|bom dia|boa tarde|boa noite)[,!.\s]+)?"
    r"(?:(?:o\s+)?meu nome (?:e|é)|me chamo|eu sou (?:a|o)|sou (?:a|o)|sou|"
    r"(?:e|é) (?:a|o)|aqui (?:e|é) (?:a|o)|pode (?:ser|colocar))[:,\s]+",
    re.IGNORECASE,
)
_NAO_E_NOME = {
    "sim", "nao", "ok", "oi", "ola", "pode", "isso", "s", "n", "beleza", "certo",
    "confirmo", "obrigada", "obrigado", "quero", "marcar", "agendar", "horario",
    "cancelar", "remarcar", "amanha", "hoje", "corte", "escova", "tudo", "bem",
}  # fmt: skip
_PARTICULAS = {"da", "de", "do", "das", "dos", "e"}


def extrair_nome(texto: str) -> str | None:
    """Lê o nome que a cliente informou, sem IA. Devolve None se não parecer um nome."""
    t = re.sub(r"\s+", " ", texto).strip().strip(".!,;:")
    t = _PREFIXOS_NOME.sub("", t).strip().strip(".!,;:")
    if not (2 <= len(t) <= 60) or not re.fullmatch(r"[^\W\d_]+(?:[ '.-]+[^\W\d_]+)*\.?", t):
        return None
    palavras = t.split()
    if len(palavras) > 6 or any(normalizar(p) in _NAO_E_NOME for p in palavras):
        return None
    if t.islower() or t.isupper():
        t = " ".join(
            p.lower() if i and p.lower() in _PARTICULAS else p.capitalize()
            for i, p in enumerate(t.split())
        )
    return t


def desistiu(texto: str) -> bool:
    t = normalizar(texto).strip(" .!")
    return bool(
        re.fullmatch(r"(n|nao|não|nao quero|desisto|deixa|deixa pra la|esquece|cancela(r)?)", t)
        or t.startswith("nao ")
    )


def extrair_data(texto: str, hoje: date) -> date | None:
    t = normalizar(texto)
    if "depois de amanha" in t:
        return hoje + timedelta(days=2)
    if "amanha" in t:
        return hoje + timedelta(days=1)
    if re.search(r"\bhoje\b", t):
        return hoje
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2))
        ano = int(m.group(3)) if m.group(3) else hoje.year
        if ano < 100:
            ano += 2000
        try:
            d = date(ano, mes, dia)
        except ValueError:
            return None
        if not m.group(3) and d < hoje:
            d = date(ano + 1, mes, dia)
        return d
    m = re.search(r"\bdia (\d{1,2})\b", t)
    if m:
        dia = int(m.group(1))
        ano, mes = hoje.year, hoje.month
        for _ in range(2):
            try:
                d = date(ano, mes, dia)
                if d >= hoje:
                    return d
            except ValueError:
                pass
            mes, ano = (1, ano + 1) if mes == 12 else (mes + 1, ano)
        return None
    for nome, wd in DIAS_SEMANA.items():
        if re.search(rf"\b{nome}\b", t):
            dias = (wd - hoje.weekday()) % 7
            return (
                hoje + timedelta(days=dias or 7) if "que vem" in t else hoje + timedelta(days=dias)
            )
    return None


def extrair_hora(texto: str) -> time | None:
    t = normalizar(texto)
    m = re.search(r"\b(\d{1,2})\s*(?:h|:|horas?)\s*(\d{2})?\b", t)
    if not m:
        m = re.search(r"\bas (\d{1,2})(?::(\d{2}))?\b", t)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if ("tarde" in t or "noite" in t) and h < 12:
        h += 12
    if 0 <= h < 24 and 0 <= mi < 60:
        return time(h, mi)
    return None


def extrair_periodo(texto: str) -> str | None:
    t = normalizar(texto)
    for p in ("manha", "tarde", "noite"):
        if re.search(rf"\b{p}\b", t):
            return p
    return None


def reais(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_por_extenso(d: date) -> str:
    return f"{NOMES_DIAS[d.weekday()]}, {d.day} de {NOMES_MESES[d.month - 1]}"


# ---------------------------------------------------------------- cortesia (spec 012)
@dataclass
class Cortesia:
    """Cumprimento, agradecimento e despedida reconhecidos sem IA, e o que sobrou do texto."""

    cumprimento: str | None = None  # "periodo" (bom dia...) ou "simples" (oi)
    agradecimento: bool = False
    despedida: bool = False
    so_emoji: bool = False
    resto: str = ""


_PERIODO = r"(?:bom dia|boa tarde|boa noite)"
_SIMPLES = r"(?:oi+e?|ola+|opa|e ai|eai|hey)"
_TUDO_BEM = r"(?:(?:tudo|td) (?:bem|bom|certo|joia)|como vai(?: voce)?)"
_AGRADECE = (
    r"(?:(?:muito |mt )?(?:obrigad[ao]|brigad[ao]|obrigadinh[ao]|obg|brigadinh[ao])|valeu|vlw|"
    r"(?:eu )?agradeco|grat[ao])"
    r"(?: (?:mesmo|demais|viu|por tudo|pela atencao|pela ajuda|querid[ao]))*"
)
_DESPEDE = (
    r"(?:tchau(?: tchau)?|ate (?:logo|mais|breve|amanha|la|depois)|"
    r"bjs?|beijos?|beijinhos?|abracos?|bo[ma] (?:final|fim) de semana|"
    r"(?:tenha )?(?:um |uma )?(?:otim[ao]|excelente) (?:dia|tarde|noite|semana))"
)
_INICIO = re.compile(
    rf"(?:(?P<periodo>{_PERIODO})|(?P<simples>{_SIMPLES})|(?P<tudo>{_TUDO_BEM})|"
    rf"(?P<agradece>{_AGRADECE})|(?P<despede>{_DESPEDE}))(?![a-z0-9])"
)


def _espelho(texto: str) -> str:
    """Sem acento e em minúsculas, com o mesmo tamanho do original. Símbolos viram espaço."""
    saida = []
    for ch in texto:
        base = normalizar(ch)[:1] or " "
        saida.append(base if base.isalnum() or base in "?" else " ")
    return "".join(saida)


def separar_cortesia(texto: str) -> Cortesia:
    texto = unicodedata.normalize("NFC", texto)
    espelho = _espelho(texto)
    c = Cortesia()
    if not any(ch.isalnum() for ch in espelho):
        c.so_emoji = bool(texto.strip()) and "?" not in espelho
        c.resto = "" if c.so_emoji else texto.strip()
        return c
    pos = fim_cumprimento = 0
    while True:
        while pos < len(espelho) and espelho[pos] in " ?":
            pos += 1
        trecho = espelho[pos:]
        m = _INICIO.match(trecho)
        if not m:
            break
        if m["tudo"] and not (c.cumprimento or trecho[m.end() :].lstrip().startswith("?")):
            break  # "tudo bem" sozinho pode ser um "sim", não um cumprimento
        if m["periodo"]:
            c.cumprimento = "periodo"
        elif m["simples"] or m["tudo"]:
            c.cumprimento = c.cumprimento or "simples"
        elif m["agradece"]:
            c.agradecimento = True
        elif m["despede"]:
            c.despedida = True
        pos += m.end()
        if not (c.agradecimento or c.despedida):
            fim_cumprimento = pos
    if any(ch.isalnum() for ch in espelho[pos:]):
        # Só o cumprimento sai do pedido: "até amanhã de manhã dá?" precisa chegar inteiro.
        c.resto = texto[fim_cumprimento:].lstrip("? \t\n,.!;:-").rstrip(" \t\n,.!;:-")
        c.agradecimento = c.despedida = False
    return c


def sem_emojis(texto: str) -> str:
    return "".join(
        ch for ch in texto if unicodedata.category(ch) not in ("So", "Sk", "Cf", "Mn")
    ).strip()


def saudacao_do_horario(hora: int) -> tuple[str, str]:
    if 5 <= hora < 12:
        return "Bom dia", "☀️"
    if 12 <= hora < 18:
        return "Boa tarde", "😊"
    return "Boa noite", "🌙"
