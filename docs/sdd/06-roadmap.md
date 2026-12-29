# Roadmap e riscos — Agente de Agendamento do Salão

## Roadmap e riscos

### Fases e marcos

- Desenvolvimento com o número de teste gratuito da Meta
- Criar agente de conversa
- Criar integração com agenda do google
- Teste de agendamento do cliente
- Migração para o número oficial do salão na API oficial (produção)

### Riscos e mitigação

- Aprovação da conta do WhatsApp Business demora — começar o processo cedo
- Agente entender errado e marcar horário errado — confirmação explícita antes de criar o evento
- Conflito com edições manuais no Calendar — sempre consultar o Calendar na hora de confirmar
- Custo por mensagem do WhatsApp e do LLM — medir desde o início
- Camada gratuita do Gemini usa o conteúdo para melhorar produtos e permite revisão humana — enviar ao modelo só o texto da mensagem, sem telefone; migrar para o plano pago (centavos por mês) se o cliente exigir
- Mudança ou fim das camadas gratuitas — alerta de orçamento e arquitetura simples de migrar

### Premissas

- O salão tem um único profissional, que também é o dono
- O profissional usa uma agenda no Google Calendar do salão
- O salão tem um número de WhatsApp dedicado
- O uso deve caber nas camadas gratuitas do Google Cloud e do Gemini

### Perguntas em aberto

- Qual o nome do salão do cliente?
- O número atual do salão será migrado para a API oficial ou será um número novo?

### Partes interessadas e aprovação

Cliente aprova escopo e cada entrega; Léo aprova decisões técnicas

## Módulos por prioridade

### MVP

- [Configuração do salão](../../specs/001-configuracao-do-salao/spec.md)
- [Integração Google Calendar](../../specs/002-integracao-google-calendar/spec.md) (depende de: Configuração do salão)
- [Integração WhatsApp](../../specs/003-integracao-whatsapp/spec.md)
- [Agente de conversa](../../specs/004-agente-de-conversa/spec.md) (depende de: Integração Google Calendar, Integração WhatsApp)
- [Lembretes](../../specs/005-lembretes/spec.md) (depende de: Agente de conversa)
- [Atendimento humano](../../specs/006-atendimento-humano/spec.md) (depende de: Integração WhatsApp)
- [Nome da cliente](../../specs/010-nome-da-cliente/spec.md) (depende de: Agente de conversa)
- [Dúvidas sobre serviços](../../specs/011-duvidas-sobre-servicos/spec.md) (depende de: Configuração do salão, Agente de conversa)
- [Conversa humanizada](../../specs/012-conversa-humanizada/spec.md) (depende de: Agente de conversa, Atendimento humano)

### Versão 1.1

- [Painel do salão](../../specs/007-painel-do-salao/spec.md) (depende de: Configuração do salão)

### Futuro

- [Relatórios](../../specs/008-relatorios/spec.md) (depende de: Painel do salão)

