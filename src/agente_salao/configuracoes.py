"""Configurações do serviço lidas de variáveis de ambiente (segredos nunca ficam no código)."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ambiente: Literal["local", "teste", "producao"] = "local"

    # Adaptadores: "fake"/"memoria"/"regras" para desenvolvimento local e testes
    calendario: Literal["fake", "google"] = "fake"
    canal: Literal["fake", "meta"] = "fake"
    interpretador: Literal["regras", "gemini"] = "regras"
    armazenamento: Literal["memoria", "firestore"] = "memoria"
    transcritor: Literal["desligado", "fake", "google"] = "desligado"

    config_salao_arquivo: str = "config/salao.yaml"
    telefone_dono: str = ""

    google_calendar_id: str = ""
    firestore_projeto: str | None = None

    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_api_versao: str = "v24.0"
    whatsapp_modelo_lembrete: str = "lembrete_agendamento"
    whatsapp_idioma_modelo: str = "pt_BR"

    gemini_api_key: str = ""
    gemini_modelo: str = "gemini-3.5-flash-lite"

    # Transcrição de áudios (spec 003): abaixo desta confiança, o áudio passa para o dono
    transcricao_idioma: str = "pt-BR"
    transcricao_confianca_minima: float = 0.6

    tarefa_token: str = ""

    # Simulador web (spec 009): vazio desliga; nunca liga com AMBIENTE=producao
    simulador_chave: str = ""


@lru_cache
def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
