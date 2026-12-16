# Constituição — Agente de Agendamento do Salão

> Princípios que governam todas as specs, planos e implementações. Mudanças aqui exigem aprovação dos responsáveis.

## Constituição

### Nome do projeto

Agente de Agendamento do Salão

### Identificador do repositório

agente-salao

### Responsáveis

- Dono do produto: o cliente (dono do salão)
- Responsável técnico e dev: Léo

### Princípios inegociáveis

- Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- O Google Calendar é a fonte da verdade da agenda
- O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- Dados de clientes protegidos conforme a LGPD

### Convenções de código

- Código, commits e docs em português
- Conventional Commits
- Lint e formatação automáticos

### Definição de pronto

- Spec aprovada
- Testes de aceitação passando
- Revisado
- Documentação atualizada

### Regras para agentes de IA

- Agentes podem escrever código e testes e abrir PR sozinhos
- Mudanças na spec, merge e deploy em produção exigem aprovação do Léo

## Governança

- Esta constituição prevalece sobre qualquer outra prática.
- Toda spec e todo plano passam pela checagem dos princípios acima.
- Versão 1.0 — ratificada em 2026-12-15.
- Versão 1.1 — 2026-12-16: o princípio "nunca dois clientes no mesmo horário" passa a permitir atendimento simultâneo nos serviços liberados pelo dono, até o limite de cada serviço (pedido do cliente; aprovado pelo Léo em 2026-12-16).
