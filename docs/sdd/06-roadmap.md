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

- De quanto em quanto tempo cada serviço precisa de retoque?
- Quais pacotes o salão vende, com quantas sessões e parcelas? Quantos dias antes lembrar do vencimento?
- Quais produtos vende, com que preços, e quando cobra: na encomenda ou na retirada?
- Quantas clientes, pacotes e encomendas por mês?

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

### Versão completa

Ordem aprovada pelo Léo em 2026-12-29. Cada etapa tem spec própria e é mostrada ao cliente no número de teste quando fica pronta.

1. [Fotos e áudios para o dono](../../specs/013-midia-para-o-dono/spec.md) e [Exclusão de dados](../../specs/014-exclusao-de-dados/spec.md) (dependem de: Atendimento humano)
2. [Painel do salão](../../specs/007-painel-do-salao/spec.md): agenda, clientes, serviços e autorização para receber convites (depende de: Configuração do salão)
3. [Lembrete de retoque](../../specs/015-lembrete-de-retoque/spec.md) (depende de: Painel). Exige autorização da cliente e mudança na política de privacidade, que hoje diz que os dados não são usados para propaganda
4. [Pacotes, sessões e parcelas](../../specs/016-pacotes-e-parcelas/spec.md) (depende de: Painel)
5. [Produtos e encomendas](../../specs/017-produtos-e-encomendas/spec.md) (depende de: Painel)
6. Teste completo com o cliente

### Futuro

- [Relatórios](../../specs/008-relatorios/spec.md) (depende de: Painel do salão)

