# Spec: Integração WhatsApp

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: —
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Receber as mensagens dos clientes pela API oficial do WhatsApp (Meta Cloud API) e enviar respostas e modelos de mensagem. Desenvolvimento com o número de teste gratuito da Meta.

## Histórias de usuário

- Como cliente, quero conversar com o salão pelo WhatsApp
- Como dev, quero testar tudo de graça com o número de teste da Meta antes de usar o número do salão

## Critérios de aceitação

- [ ] Dado a verificação do webhook pela Meta com o token certo, quando ela chega, então o desafio é devolvido
- [ ] Dado uma mensagem de texto recebida com assinatura válida, quando o webhook chega, então ela é repassada ao agente e o webhook responde 200
- [ ] Dado um webhook com assinatura inválida, quando ele chega, então é recusado com 401 e registrado no log
- [ ] Dado a mesma mensagem entregue duas vezes pela Meta, quando o webhook chega, então ela é processada uma vez só
- [ ] Dado uma mensagem que não é texto (áudio, foto), quando chega, então o cliente recebe um pedido educado para escrever em texto
- [ ] Dado qualquer pessoa, quando abre `/privacidade` (ou `/exclusao-de-dados`), então vê a política de privacidade do salão conforme a LGPD, com como pedir a exclusão dos dados (exigida pela Meta para publicar o app)
- [ ] Dado um lembrete a enviar fora da janela de 24 horas, quando ele é enviado, então usa um modelo de mensagem aprovado
- [ ] Dado um aviso de agendamento feito pelo dono para um cliente (`#marcar`, spec 006), quando ele é enviado, então usa um modelo de mensagem aprovado, porque o cliente pode estar fora da janela de 24 horas — **pendente de aprovação do Léo**

## Entidades envolvidas

Conversa, Cliente (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Webhooks validados por assinatura (X-Hub-Signature-256)
- Fora da janela de 24 horas, só modelos aprovados
- Nunca enviar mensagens reais para clientes fora do ambiente de produção aprovado

## Fora de escopo deste módulo

- Mensagens de áudio transcritas
- Botões interativos (podem vir depois)
- Marketing

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- Cliente identificado pelo telefone (`wa_id`); quando a Meta mandar só o identificador de usuário (usuários com nome de usuário), ele é usado no lugar
- Retenção dos dados declarada na política: até 12 meses após o último atendimento (valor proposto; ajustar com o cliente)
- Modelo de lembrete: `lembrete_agendamento`, em português, com nome, serviço, data e hora
- Modelo de aviso de agendamento (**pendente de aprovação do Léo**): `aviso_agendamento`, categoria Utilidade, em português, com nome, serviço, nome do salão, situação (`marcado` ou `remarcado`), data e hora. Corpo proposto: `Olá, {{1}}! Seu horário de {{2}} no {{3}} está {{4}} para {{5}}, às {{6}}.`

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
