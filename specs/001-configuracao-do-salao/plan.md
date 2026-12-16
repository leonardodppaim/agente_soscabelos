# Plano técnico: Configuração do salão

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- Arquivo `config/salao.yaml` com exemplo em `config/salao.exemplo.yaml`

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

`ConfiguracaoSalao`: nome, fuso, telefone_dono, horario_funcionamento (dia da semana → lista de faixas), intervalo_minutos, antecedencia_minima_min, horizonte_dias, antecedencia_cancelamento_horas, horas_lembrete.
`Servico`: id, nome, duracao_min, preco (opcional), sinonimos.
Guardados no Firestore no documento `configuracao/salao`.

## Contratos

- Comando `python -m agente_salao.configuracao carregar config/salao.yaml`
- Função `faixas_abertas(dia) -> list[Faixa]` usada pela disponibilidade

## Estratégia de testes

Unitários para validação do YAML e para as faixas de funcionamento por dia.

## Riscos

- Dono esquecer de atualizar o arquivo: no MVP a mudança é feita pelo dev; o painel resolve na 1.1.
