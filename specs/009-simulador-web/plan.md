# Plano técnico: Simulador web

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Reaproveita `Agente`, o `Calendario` e o `Interpretador` do serviço; troca só o canal (captura as saídas) e o repositório (memória)

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite: o simulador usa a mesma agenda, a mesma checagem e a mesma trava do agente real
- [x] O Google Calendar é a fonte da verdade da agenda: os horários do simulador são eventos reais na agenda de testes
- [x] O agente nunca confirma nada que não esteja na agenda: código do agente sem mudanças
- [x] Dados de clientes protegidos conforme a LGPD: só clientes fictícias; desligado em produção; acesso por chave

## Modelo de dados

`SessaoSimulador` (memória): id de 6 dígitos, `Agente` próprio (configuração copiada, dono fictício, canal de captura, `RepositorioMemoria`), clientes fictícias `999{id}{1..5}`, dono `999{id}0`, último uso. No máximo 50 sessões; as mais antigas saem primeiro.

## Contratos

- `GET /simulador` — página
- `POST /simulador/api/sessao` — cria a sessão e devolve clientes, dono, nome do salão e hora
- `POST /simulador/api/mensagem` `{sessao, contato, texto}` — devolve as saídas do agente
- `POST /simulador/api/lembretes` `{sessao}` — devolve as saídas e quantos lembretes foram enviados
- `POST /simulador/api/recomecar` `{sessao}`
- `GET /simulador/api/agenda?sessao=` — eventos das próximas três semanas e estado das conversas da sessão
- Chave no cabeçalho `X-Simulador-Chave`. Sessão desconhecida devolve 410 e a página cria outra
- Configuração: `SIMULADOR_CHAVE` (segredo). Vazia ou `AMBIENTE=producao` desliga tudo (404)

## Estratégia de testes

Testes de aceitação com `TestClient`, `CalendarioFake`, `CanalFake` e `InterpretadorRegras`, um por critério da spec, conferindo também que o canal real não recebeu nada.

## Riscos

- Abuso do link: chave longa e aleatória, desligado em produção, texto limitado a 500 caracteres.
- Agenda de testes ficar cheia de eventos de sessões abandonadas: limpeza ao criar sessão nova e no "Recomeçar".
- Cota gratuita do Gemini: uso de demonstração é baixo; se estourar, o agente cai na reserva por regras.
