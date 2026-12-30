# Produto — Agente de Agendamento do Salão

## Produto

### Problema que o projeto resolve

A recepção do salão perde tempo respondendo no WhatsApp para marcar, remarcar e cancelar horários. Mensagens ficam sem resposta fora do expediente, e acontecem conflitos de horário e faltas.

### Proposta de valor

Clientes marcam, remarcam e cancelam pelo WhatsApp a qualquer hora, e tudo cai direto na agenda do Google do salão.

### Visão do produto (aprovada pelo Léo em 2026-12-29)

O agente de agendamento passa a ser o **assistente do salão**: um só produto, um só agente e um só número de WhatsApp, com módulos que podem ser ligados ou desligados.

- WhatsApp, para a cliente: marcar, encomendar e receber avisos
- Painel, para o dono: cadastrar, acompanhar e dar baixa

### Tipo de aplicação

API / backend, Automação, Web app

### Objetivos de negócio

- 70% dos agendamentos feitos pelo agente sem ajuda humana em 3 meses
- Resposta em menos de 1 minuto, 24 horas por dia
- Reduzir faltas com lembretes automáticos (meta a combinar com o cliente)

### Métricas de sucesso

- % de agendamentos concluídos sem humano
- Tempo médio de resposta
- Taxa de faltas
- Agendamentos por semana

### O que não é objetivo

- Cobrar ou confirmar pagamentos automaticamente
- Emitir nota fiscal, controlar caixa ou estoque (se for preciso, integrar um sistema pronto)
- Campanhas em massa. O convite para retoque é individual e só para quem autorizou
- Decidir desconto, prazo ou indicação de produto: isso é do dono

### Alternativas e concorrentes

- Agenda de papel ou planilha
- Apps de agendamento (Trinks, Avec, Booksy): exigem que o cliente baixe app ou acesse link, e não conversam pelo WhatsApp

## Usuários

### Personas

- Cliente do salão: quer marcar rápido pelo WhatsApp, sem ligar
- Dono e único profissional: quer a agenda sempre certa no Google Calendar e só ser chamado nos casos difíceis

### Papéis e permissões

- Cliente: marcar, remarcar, cancelar e consultar os próprios horários pelo WhatsApp
- Dono/profissional (uma pessoa só): ver e editar a agenda, configurar serviços e horários, assumir conversas

### Jornada principal

- Cliente manda mensagem no WhatsApp
- Agente identifica o serviço desejado
- Agente oferece horários livres
- Cliente escolhe
- Agente cria o evento no Google Calendar e confirma
- Cliente recebe lembrete antes do horário e confirma ou remarca

### Volume de usuários

1 salão com um único profissional (o próprio dono); algumas centenas de conversas por mês

### Dispositivos

Celular, Desktop

### Idiomas

pt-BR

