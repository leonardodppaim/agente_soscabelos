# Arquitetura — Agente de Agendamento do Salão

## Arquitetura e stack

### Estilo de arquitetura

Monólito modular

### Frontend

_A definir_

### Backend

Python (FastAPI)

### Banco de dados

- Google Calendar para a agenda (fonte da verdade)
- Firestore, na camada gratuita, para conversas, clientes, configuração e log de auditoria

### Hospedagem e infraestrutura

- Google Cloud Run (camada gratuita)
- Cloud Scheduler para lembretes e relatório diário
- Painel do dono: página única servida pelo próprio FastAPI, sem framework, com entrada por link no WhatsApp (spec 007)
- Cloud Tasks para a espera antes de responder e novas tentativas de envio (spec 012)
- Projeto no Google Cloud com conta de faturamento e alerta de orçamento em R$ 1

### Autenticação

Conta de serviço do Google com acesso à agenda do salão (ver ADR-0001)

### Organização do repositório

Monorepo

### Padrões de código

_A definir_

## Integrações

### APIs e sistemas externos

- WhatsApp: API oficial da Meta (Cloud API); desenvolvimento e testes com o número de teste gratuito da Meta (até 5 destinatários verificados)
- Google Calendar API: ler disponibilidade e criar, mudar e apagar eventos
- Gemini API (Flash-Lite) para entender as mensagens (só texto, já sem nome e telefone)
- Google Cloud Speech-to-Text v2 para transcrever os áudios das clientes; o áudio não vai para o Gemini e não é guardado

### Pagamentos

Não se aplica no MVP

### E-mail e mensageria

WhatsApp

### Armazenamento de arquivos

Não se aplica no MVP

### Eventos e webhooks

- Webhook de mensagens recebidas do WhatsApp
- Notificações de mudança do Google Calendar (push) para manter a agenda sincronizada

### Gestão de segredos

- Google Secret Manager (camada gratuita) em produção
- Cópia de guarda criptografada no Google Drive

## Decisões

- [ADR-0001 — Stack inicial](adr/0001-stack-inicial.md)
