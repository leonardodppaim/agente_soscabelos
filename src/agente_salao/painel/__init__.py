"""Módulo 007 — Painel do salão: página do dono, com entrada por link no WhatsApp."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from fastapi import FastAPI

    from ..app import Dependencias


def registrar_painel(app: FastAPI, deps: Callable[[], Dependencias]) -> None:
    from .rotas import registrar

    registrar(app, deps)
