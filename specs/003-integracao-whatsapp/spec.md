# Spec: Integração WhatsApp

- Status: Rascunho
- Prioridade: MVP
- Depende de: —
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Receber mensagens por webhook e enviar respostas e modelos de mensagem.

## Histórias de usuário

- Como cliente, quero conversar com o salão pelo número de WhatsApp que já conheço

## Critérios de aceitação

- [ ] Dado uma mensagem recebida, quando o webhook chega com assinatura válida, então a mensagem é repassada ao agente
- [ ] Dado um webhook com assinatura inválida, quando ele chega, então é recusado e registrado no log

## Entidades envolvidas

Conversa, Cliente (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Webhooks validados por assinatura
- Mensagens iniciadas pelo salão fora da janela de 24 horas usam modelos aprovados (lembretes)

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] API oficial da Meta ou não oficial (ver ADR-0001)?
- [NEEDS CLARIFICATION] O número atual do salão será migrado para a API ou será um número novo?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
