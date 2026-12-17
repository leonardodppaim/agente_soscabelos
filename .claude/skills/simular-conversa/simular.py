"""Simula uma conversa com o agente usando adaptadores falsos (nada sai da máquina)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "src"))

from agente_salao.agente.agente import Agente  # noqa: E402
from agente_salao.agente.interpretador import InterpretadorRegras  # noqa: E402
from agente_salao.armazenamento.memoria import RepositorioMemoria  # noqa: E402
from agente_salao.calendario.fake import CalendarioFake  # noqa: E402
from agente_salao.configuracao import ler_configuracao  # noqa: E402
from agente_salao.dominio import MensagemRecebida  # noqa: E402
from agente_salao.relogio import RelogioFixo  # noqa: E402
from agente_salao.whatsapp.fake import CanalFake  # noqa: E402

DONO = "5511900000000"
CLIENTE = "5511988887777"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mensagens", nargs="*")
    p.add_argument("--roteiro", type=Path)
    p.add_argument("--agora", help="AAAA-MM-DDTHH:MM no fuso do salão")
    p.add_argument("--config", type=Path, default=RAIZ / "config" / "salao.exemplo.yaml")
    a = p.parse_args()

    mensagens = list(a.mensagens)
    if a.roteiro:
        linhas = a.roteiro.read_text(encoding="utf-8").splitlines()
        mensagens += [x for x in linhas if x.strip()]
    if not mensagens:
        p.error("informe mensagens ou --roteiro")

    config = ler_configuracao(a.config, telefone_dono=DONO)
    agora = datetime.fromisoformat(a.agora) if a.agora else datetime.now(config.tz)
    agora = agora if agora.tzinfo else agora.replace(tzinfo=config.tz)
    canal = CanalFake()
    agente = Agente(
        config,
        CalendarioFake(),
        canal,
        RepositorioMemoria(),
        InterpretadorRegras(),
        RelogioFixo(agora),
    )
    print(f"Salão: {config.nome} | agora: {agora:%d/%m/%Y %H:%M}\n")
    for n, texto in enumerate(mensagens, 1):
        dono = texto.startswith("dono:")
        contato = DONO if dono else CLIENTE
        texto = texto.removeprefix("dono:").strip()
        print(f"{'DONO' if dono else 'CLIENTE'} > {texto}")
        antes = len(canal.enviadas)
        try:
            agente.processar(
                MensagemRecebida(
                    id=f"sim{n}",
                    contato=contato,
                    texto=texto,
                    nome_perfil="Dono" if dono else "Maria Souza",
                )
            )
        except Exception as e:  # noqa: BLE001
            print(f"  !! ERRO: {e!r}")
        for destino, resposta in canal.enviadas[antes:]:
            quem = {CLIENTE: "p/ cliente", DONO: "p/ dono"}.get(destino, f"p/ {destino}")
            print(f"  AGENTE ({quem}) < " + resposta.replace("\n", "\n      "))
        for destino, modelo, params in canal.modelos:
            print(f"  MODELO {modelo} p/ {destino}: {params}")
        canal.modelos.clear()
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
