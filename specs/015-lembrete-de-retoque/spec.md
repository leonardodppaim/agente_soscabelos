# Spec: Lembrete de retoque

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: Versão completa, etapa 3
- Depende de: Painel do salão, Agente de conversa, Conversa humanizada
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Convidar a cliente a marcar o retoque quando estiver perto da hora, para ela não esquecer e o salão não perder o retorno. Só para quem autorizou.

## Histórias de usuário

- Como cliente, quero ser lembrada do retoque e marcar respondendo a mensagem
- Como cliente, quero parar de receber convites quando quiser
- Como dono do salão, quero definir o prazo de cada serviço e acompanhar os convites

## Critérios de aceitação

### Autorização

- [ ] Dado uma cliente que acabou de marcar e nunca respondeu sobre convites, quando o horário é confirmado, então o agente pergunta uma única vez se pode avisá-la perto do próximo retoque
- [ ] Dado a pergunta, quando ela responde SIM ou NÃO, então a escolha e a data ficam guardadas e aparecem no painel
- [ ] Dado a pergunta, quando ela não responde ou muda de assunto, então vale como "não aceita" e o agente não insiste
- [ ] Dado qualquer cliente, quando ela pede para parar de receber convites, então o agente para na hora e confirma
- [ ] Dado um convite enviado, quando a cliente lê, então o texto explica como parar de receber

### Envio

- [ ] Dado um serviço com prazo de retoque, quando faltam 7 dias para o prazo contado do último atendimento, então a cliente que autorizou recebe o convite
- [ ] Dado um serviço sem prazo definido, quando o tempo passa, então nenhum convite é enviado
- [ ] Dado uma cliente com qualquer horário futuro, quando chegaria a hora do convite, então ele não é enviado
- [ ] Dado um convite já enviado, quando não há resposta, então não é repetido para o mesmo atendimento
- [ ] Dado vários serviços no prazo, quando chega a hora, então a cliente recebe um convite só, e no máximo um a cada 30 dias
- [ ] Dado uma conversa com o dono em andamento, quando chegaria a hora, então o convite espera
- [ ] Dado a hora do envio, quando é fora das 9h às 18h, ou domingo, então o convite espera
- [ ] Dado um atendimento em que a cliente não veio, quando o dono marca isso no painel, então ele não conta para o convite

### Resposta

- [ ] Dado um convite, quando a cliente responde que quer, então o agente já oferece horários daquele serviço
- [ ] Dado um convite, quando ela recusa, então o agente agradece e não insiste

### Painel

- [ ] Dado um serviço, quando o dono define ou tira o prazo de retoque, então os próximos convites seguem a mudança
- [ ] Dado os convites enviados, quando o dono abre o painel, então vê para quem foram, quando e quem marcou depois

## Entidades envolvidas

Cliente, Serviço (ganha o prazo de retoque), Agendamento, Convite (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Sem autorização registrada, nenhum convite
- Dados de clientes protegidos conforme a LGPD; a política de privacidade muda antes de o primeiro convite sair
- A exclusão de dados (spec 014) apaga também os convites

## Fora de escopo deste módulo

- Promoções, campanhas em massa e cupons
- Atendimentos criados à mão no Google, que não têm o telefone da cliente

## Decisões tomadas no detalhamento

- O prazo de cada serviço é definido pelo dono no painel; enquanto estiver vazio, nada é enviado
- O convite usa um modelo aprovado na categoria marketing, a mais cara. Limite de 20 convites por dia, para evitar custo inesperado

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
