# Escopo e requisitos — Agente de Agendamento do Salão

## Escopo

### Funcionalidades do MVP

- Conversa no WhatsApp para marcar horário
- Consulta de horários livres no Google Calendar
- Criação do evento na agenda do salão
- Remarcar e cancelar pelo WhatsApp
- O dono/profissional poder fazer agendamentos e cancelamentos manuais ou enviar para uma conversa no whatsapp para ser reconhecido pelo agente
- Lembrete automático antes do horário
- Passar a conversa para um humano

### Depois do MVP

- Fotos e áudios encaminhados ao dono; exclusão automática de dados
- Painel web para o salão
- Lembrete de retoque
- Pacotes, sessões e parcelas, com lembrete de vencimento
- Encomenda de produtos, com lista de compras e aviso de chegada
- Lista de espera
- Relatórios de ocupação e faltas
- Mais de um local de atendimento

### Fora de escopo

- Pagamento online e confirmação automática de pagamento
- App nativo
- Nota fiscal, caixa e controle de estoque

### Prazo do MVP

2 meses. Em 2026-12-29 o cliente preferiu esperar os módulos da versão completa para fazer um teste único; o prazo deixou de ser restrição

### Orçamento e custo mensal aceitável

- R$ 200,00 para a criação do MVP
- Custo mensal de uso: zero na infraestrutura; só as mensagens do WhatsApp oficial (cerca de R$ 30/mês estimado)

### Equipe

Léo (dev); cliente (dono do salão e único profissional)

## Requisitos funcionais

### Histórias de usuário principais

- Como cliente, quero marcar um horário pelo WhatsApp para não precisar ligar
- Como cliente, quero remarcar ou cancelar pelo WhatsApp
- Como cliente, quero receber um lembrete antes do horário
- Como dono do salão, quero que todo agendamento apareça no Google Calendar do salão. Quero poder editar agendas manualmente.
- Como dono do salão, quero assumir a conversa quando o agente não souber responder e fazer agendamentos quando o cliente vem consultar presencialmente no balcao.

### Regras de negócio

- Um horário só é oferecido se estiver livre no Google Calendar do salão
- A duração do evento é a duração do serviço
- Respeitar o horário de funcionamento e as folgas e bloqueios do profissional
- Cancelamento com antecedência mínima de X horas (a definir)
- Lembrete enviado X horas antes (a definir)

### Critérios de aceitação gerais

- Dado um horário livre, quando o cliente escolhe esse horário, então o evento é criado no Google Calendar e o cliente recebe a confirmação
- Dado um horário ocupado, quando o cliente pede esse horário, então o agente oferece as alternativas mais próximas

### Notificações

- WhatsApp: confirmação, lembrete e aviso de cancelamento para o cliente
- Aviso para a recepção quando a conversa for passada para humano

### Relatórios e exportações

Relatórios diários com atualizações (horarios marcados, alterados ou cancelados) e visão geral do dia seguinte. Por mensagem de texto no whatsapp para o dono e profissional.

> [NEEDS CLARIFICATION] O relatório diário por WhatsApp entra no MVP ou fica no módulo Relatórios (Futuro)?

## Requisitos não funcionais

### Desempenho

Responder ao cliente em até 60 segundos

### Disponibilidade

99%

### Segurança

- Webhooks validados por assinatura
- Segredos fora do código
- Acesso ao Google por conta de serviço com o mínimo de permissões (só a agenda do salão)
- Log de auditoria dos agendamentos

### Dados pessoais e LGPD

- Dados: nome, telefone e histórico de agendamentos
- Base legal: execução de contrato (prestação do serviço)
- Retenção: até 12 meses depois do último atendimento, como na política de privacidade publicada; exclusão a pedido do titular (spec 014)

### Acessibilidade

Sem requisito formal

### Escalabilidade

Sem previsão

### Observabilidade

- Logs estruturados das conversas e chamadas às APIs
- Alerta quando falhar envio no WhatsApp ou escrita no Calendar

