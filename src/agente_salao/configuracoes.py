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
    whatsapp_modelo_aviso_dono: str = "aviso_dono"  # aviso ao dono fora das 24 horas
    whatsapp_modelo_aviso_cliente: str = "aviso_horario"  # mudança feita pelo dono no painel
    whatsapp_modelo_convite: str = "convite_retoque"  # lembrete de retoque (spec 015)
    whatsapp_modelo_parcela: str = "lembrete_parcela"  # parcela perto do vencimento (spec 016)
    whatsapp_modelo_encomenda: str = "encomenda_chegou"  # produto chegou (spec 017)
    whatsapp_idioma_modelo: str = "pt_BR"

    gemini_api_key: str = ""
    gemini_modelo: str = "gemini-3.5-flash-lite"

    # Transcrição de áudios (spec 003): abaixo desta confiança, o áudio passa para o dono
    transcricao_idioma: str = "pt-BR"
    transcricao_confianca_minima: float = 0.6

    tarefa_token: str = ""

    # Espera antes de responder (spec 012), em segundos. "desligado" responde na hora.
    agendador: Literal["desligado", "cloudtasks"] = "desligado"
    espera_primeira_min: int = 30
    espera_primeira_max: int = 50
    espera_seguinte_min: int = 8
    espera_seguinte_max: int = 15
    digitando_segundos: int = 20  # o WhatsApp mostra "digitando..." por até 25 segundos
    tarefas_regiao: str = "us-central1"
    tarefas_fila: str = "respostas"
    url_servico: str = ""

    # Exclusão de dados (spec 014). Mudar o prazo exige mudar a política de privacidade.
    retencao_dias: int = 365
    retencao_max_por_dia: int = 50

    # Simulador web (spec 009): vazio desliga; nunca liga com AMBIENTE=producao
    simulador_chave: str = ""


@lru_cache
def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
