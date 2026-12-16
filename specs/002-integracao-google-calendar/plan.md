# Plano técnico: Integração Google Calendar

> Preencher somente depois da spec aprovada.

## Contexto técnico

- Stack: Python (FastAPI) · persistência conforme ADR-0001
- Padrões: _A definir_

## Checagem da constituição

- [ ] Nunca marcar dois clientes no mesmo horário
- [ ] O Google Calendar é a fonte da verdade da agenda
- [ ] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [ ] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

_Campos e onde ficam guardados (Calendar ou armazenamento auxiliar)._

## Contratos

_Endpoints, webhooks, eventos ou interfaces públicas._

## Estratégia de testes

Tipos: Unitários, Integração, E2E · Cobertura mínima: _A definir_

## Riscos

_A preencher._
