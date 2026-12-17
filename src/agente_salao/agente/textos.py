"""Utilidades de texto: normalização, datas relativas e remoção de dados pessoais."""

from __future__ import annotations

import re
import unicodedata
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


def data_por_extenso(d: date) -> str:
    return f"{NOMES_DIAS[d.weekday()]}, {d.day} de {NOMES_MESES[d.month - 1]}"
