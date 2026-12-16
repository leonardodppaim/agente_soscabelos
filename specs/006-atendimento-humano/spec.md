# Spec: Atendimento humano

- Status: Rascunho
- Prioridade: MVP
- Depende de: Integração WhatsApp
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Passar a conversa para a recepção e devolver ao agente depois.

## Histórias de usuário

- Como recepcionista, quero assumir a conversa quando o agente não souber responder
- Como recepcionista, quero fazer agendamentos para clientes que vêm ao balcão

## Critérios de aceitação

- [ ] Dado uma conversa passada para humano, quando o cliente manda nova mensagem, então o agente não responde até a conversa ser devolvida
- [ ] Dado uma conversa passada para humano, quando isso acontece, então a recepção recebe um aviso

## Entidades envolvidas

Conversa (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Na dúvida, o agente passa para um humano

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] Como a recepção devolve a conversa ao agente?
- [NEEDS CLARIFICATION] O agendamento de balcão é feito direto no Calendar ou por mensagem ao agente?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
