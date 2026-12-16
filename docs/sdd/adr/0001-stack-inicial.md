# ADR-0001 — Stack inicial

- Status: Proposto
- Data: 2026-12-15
- Responsáveis: Léo (técnico); cliente (aprova custos)

## Contexto

A recepção do salão perde tempo respondendo no WhatsApp para marcar, remarcar e cancelar horários. Mensagens ficam sem resposta fora do expediente, e acontecem conflitos de horário e faltas.

Restrições: R$ 200,00 para a criação; **custo mensal de uso zero**. Prazo do MVP: 2 meses. Equipe: um dev (Léo). O salão tem **um único profissional, que é o próprio dono**. Volume: algumas centenas de conversas por mês.

## Decisão

| Peça | Escolha | Custo de uso |
|---|---|---|
| Backend | Python + FastAPI, monólito modular em monorepo | — |
| Hospedagem | Google Cloud Run | Zero na camada gratuita (2 milhões de requisições/mês) |
| Tarefas agendadas (lembretes, relatório diário) | Cloud Scheduler chamando o Cloud Run | Zero (3 jobs gratuitos por conta de faturamento) |
| Agenda | Google Calendar API, uma agenda do salão | Zero |
| Dados auxiliares (conversas, clientes, configuração, auditoria) | Firestore | Zero na camada gratuita (1 GiB; 50 mil leituras e 20 mil escritas por dia) |
| Segredos | Secret Manager (cópia de guarda criptografada no Drive) | Zero (6 versões ativas) |
| LLM | Gemini API, modelo Flash-Lite, camada gratuita | Zero dentro dos limites diários |
| WhatsApp | API oficial da Meta (Cloud API). Desenvolvimento com o número de teste gratuito da Meta | Teste: zero (até 5 destinatários verificados). Produção: cerca de US$ 0,0068 por mensagem enviada no Brasil desde 01/10/2026 (≈ R$ 30/mês) |
| Acesso ao Google Calendar | Conta de serviço do Google com a agenda do salão compartilhada com ela (no Cloud Run, a identidade do próprio serviço; sem arquivo de chave) | Zero |

Observações:
- O Google Cloud exige conta de faturamento (cartão) mesmo na camada gratuita. Configurar alerta de orçamento em R$ 1 e limites de instâncias do Cloud Run (máximo 1).
- O código fala com o WhatsApp por uma interface (`CanalMensagens`), com um adaptador por provedor. Trocar de provedor não muda o agente.
- Decisão do Léo em 16/12/2026: testes com o número gratuito da Meta e produção pela API oficial. Ao ir para produção, cadastrar forma de pagamento na Meta e aprovar os modelos de mensagem (lembretes).

## Alternativas consideradas

- Rust: descartado pelo prazo e pelo ecossistema de integrações.
- Render ou Fly.io: o plano gratuito do Render dorme após inatividade (atrasa o primeiro webhook); o Fly.io não tem mais plano gratuito.
- WhatsApp não oficial (Evolution API, WAHA): custo zero, mas viola os termos do WhatsApp, com risco de banimento do número, e exige servidor sempre ligado; descartado.
- Sem nenhum armazenamento além do Calendar: não guarda estado de conversa nem auditoria; descartado.
- Planilha Google como banco: possível, mas lenta e sem transações; Firestore é gratuito e mais simples de testar.
- LLM pago: centavos por mês; fica como plano B se o cliente não aceitar a camada gratuita (ver LGPD abaixo).

## Consequências

- O Calendar é consultado na hora de confirmar cada horário, para respeitar edições manuais.
- **LGPD:** na camada gratuita, o Google usa o conteúdo enviado ao Gemini para melhorar produtos e pode ter revisão humana. Mitigação: enviar ao modelo só o texto necessário, sem telefone nem nome; registrar isso na política de privacidade do salão.
- Camadas gratuitas podem mudar com aviso de 30 dias; a arquitetura simples permite migrar.
- O único custo de uso em produção é o das mensagens do WhatsApp oficial; para reduzir, juntar informação em menos mensagens.

## Fontes

- [Preços de mensagens do WhatsApp Business Platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages/)
- [Camada gratuita do Google Cloud](https://docs.cloud.google.com/free)
- [Preços do Cloud Scheduler](https://cloud.google.com/scheduler/pricing)
- [Termos adicionais da Gemini API](https://ai.google.dev/gemini-api/terms)
