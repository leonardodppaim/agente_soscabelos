# Contexto para agentes — Agente de Agendamento do Salão

Clientes marcam, remarcam e cancelam pelo WhatsApp a qualquer hora, e tudo cai direto na agenda do Google do salão.

## Antes de qualquer mudança

1. Leia `docs/sdd/00-constituicao.md`. Os princípios são inegociáveis.
2. Não implemente nada que não esteja numa spec aprovada em `specs/`.
3. Ordem obrigatória: spec.md → plan.md → tasks.md → código.
4. Se a spec estiver errada ou incompleta, atualize a spec primeiro e peça aprovação.
5. Marque `[NEEDS CLARIFICATION]` em vez de adivinhar.

## Stack

- Arquitetura: Monólito modular
- Backend: Python (FastAPI)
- Persistência: Google Calendar (agenda, fonte da verdade) + Firestore (conversas, clientes, configuração, auditoria)
- Integrações: WhatsApp (adaptador; provedor em decisão), Google Calendar API, Gemini API, Google Cloud Speech-to-Text (áudios)
- Hospedagem: Google Cloud Run + Cloud Scheduler + Secret Manager, tudo na camada gratuita
- Detalhes e motivos: `docs/sdd/adr/0001-stack-inicial.md`
- CI: GitHub Actions

## Convenções

- Código, commits e docs em português
- Conventional Commits
- Lint e formatação automáticos

## Definição de pronto

- Spec aprovada
- Testes de aceitação passando
- Revisado
- Documentação atualizada

## Limites para agentes

- Agentes podem escrever código e testes e abrir PR sozinhos
- Mudanças na spec, merge e deploy em produção exigem aprovação do Léo
- Nunca enviar mensagens reais de WhatsApp para clientes nem escrever na agenda de produção fora do ambiente de produção aprovado.
- Nunca colocar segredos no repositório.
- Não enviar telefone nem nome do cliente ao LLM; só o texto necessário da conversa.
