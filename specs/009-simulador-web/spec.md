# Spec: Simulador web

- Status: Em revisão (escrita a pedido do Léo em 2026-12-17; aguardando aprovação do texto)
- Prioridade: Apoio ao MVP (demonstração enquanto o WhatsApp não está ligado)
- Depende de: Integração Google Calendar, Agente de conversa, Lembretes, Atendimento humano
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Deixar o dono do salão testar o agente pelo navegador do celular ou do computador, com clientes fictícias, usando o código real do agente, a agenda de testes do Google e o Gemini, sem enviar nenhuma mensagem de WhatsApp.

## Histórias de usuário

- Como dono do salão, quero conversar com o agente como se fosse uma cliente, para ver como ele atende antes de ligar o WhatsApp
- Como dono do salão, quero ver os horários aparecendo na agenda do Google enquanto testo
- Como dono do salão, quero testar os comandos do dono e os lembretes sem afetar clientes reais
- Como Léo, quero mandar um link para o cliente testar sem que qualquer pessoa da internet consiga mexer na agenda

## Critérios de aceitação

- [ ] Dado o simulador sem chave configurada, quando alguém abre a página ou chama a API, então recebe "não encontrado"
- [ ] Dado o serviço com `AMBIENTE=producao`, quando alguém abre o simulador, então recebe "não encontrado", mesmo com chave configurada
- [ ] Dado um pedido à API do simulador com chave errada ou sem chave, quando ele chega, então é recusado
- [ ] Dado um visitante que abre o simulador com a chave certa, quando a página carrega, então ele recebe uma sessão própria com cinco clientes fictícias e um dono fictício, todos com números que não existem
- [ ] Dado uma sessão nova, quando ela é criada, então três clientes fictícias já têm um horário marcado na agenda, para testar lembrete, cancelamento e remarcação
- [ ] Dado uma mensagem de uma cliente fictícia, quando o agente responde, então a resposta aparece na página e nada é enviado pelo WhatsApp
- [ ] Dado uma marcação confirmada no simulador, quando ela é feita, então o evento aparece na agenda de testes do Google
- [ ] Dado um evento de outra pessoa na agenda (real ou de outra sessão), quando o simulador calcula horários livres, então trata como ocupado, como o agente real
- [ ] Dado o botão de lembretes, quando é acionado, então só as clientes fictícias da sessão recebem lembrete, e nenhum evento de outra pessoa é marcado como lembrado
- [ ] Dado uma cliente fictícia que pede para falar com uma pessoa, quando a conversa passa para humano, então o aviso vai para o dono fictício da sessão, nunca para o dono real
- [ ] Dado um comando do dono fictício que muda a configuração (como `#simultaneo`), quando é executado, então não muda a configuração do agente real
- [ ] Dado o botão "Recomeçar", quando é acionado, então os eventos futuros da sessão saem da agenda e a sessão volta ao começo
- [ ] Dado eventos de sessões que não existem mais (por exemplo, depois de o serviço reiniciar), quando uma sessão nova é criada, então esses eventos futuros são removidos da agenda
- [ ] Dado o simulador aberto num celular, quando a pessoa usa, então consegue alternar entre conversa, agenda e dono sem rolar a página para o lado

## Entidades envolvidas

Conversa, Agendamento e Configuração do salão (ver [domínio](../../docs/sdd/03-dominio.md)). Nova entidade de apoio: Sessão do simulador (clientes fictícias, dono fictício), que vive só na memória do serviço.

## Regras de negócio aplicáveis

- Nunca enviar mensagens reais de WhatsApp pelo simulador
- O simulador só escreve na agenda configurada no serviço, que hoje é a agenda de testes; ele fica desligado em produção
- Nenhum dado de cliente real aparece no simulador: eventos que não são da sessão aparecem só como ocupados, sem título nem nome
- Números fictícios têm 10 dígitos e começam com 999, um formato que nenhum telefone real tem

## Fora de escopo deste módulo

- Simular falhas do WhatsApp (janela de 24 horas, número fora da lista de teste)
- Guardar as sessões depois de o serviço reiniciar
- Contas ou senhas por visitante: o acesso é por um link com chave

## Decisões tomadas no detalhamento

Propostas pelo dev; valem depois da aprovação desta spec.

- Acesso por link com chave (`/simulador?chave=...`); a chave fica no Secret Manager e o script de implantação mostra o link
- Cada visitante tem sua sessão, para duas pessoas testando ao mesmo tempo não misturarem as conversas; os horários de todas aparecem na mesma agenda, como na vida real
- O relógio é o real. O botão de lembretes dispara agora o lembrete que a rotina mandaria um dia antes de cada horário da sessão nos próximos três dias
- O interpretador é o mesmo do serviço (Gemini, com reserva por regras); as clientes são fictícias, então nenhum dado pessoal vai ao modelo
- Agenda usada: a mesma configurada no serviço (`GOOGLE_CALENDAR_ID`), que o Léo informou ser uma agenda de testes

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
