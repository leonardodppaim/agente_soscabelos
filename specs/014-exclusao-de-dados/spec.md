# Spec: Exclusão de dados

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: Versão completa, etapa 1
- Depende de: Integração Google Calendar, Atendimento humano, Lembretes
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Cumprir o que a política de privacidade já promete: apagar os dados da cliente 12 meses depois do último atendimento e atender pedidos de exclusão em até 15 dias.

## Histórias de usuário

- Como cliente, quero que meus dados sejam apagados quando eu pedir
- Como cliente antiga, quero que o salão não guarde meus dados para sempre
- Como dono do salão, quero cumprir a LGPD sem precisar lembrar de apagar nada

## Critérios de aceitação

### Exclusão automática

- [ ] Dado uma cliente sem horário futuro e com o último atendimento há mais de 12 meses, quando a rotina diária roda, então os dados dela são apagados
- [ ] Dado alguém que conversou e nunca marcou, quando a última mensagem faz 12 meses, então os dados são apagados
- [ ] Dado uma cliente com horário futuro, quando a rotina roda, então nada dela é apagado
- [ ] Dado uma cliente que voltou a conversar há menos de 12 meses, quando a rotina roda, então nada dela é apagado
- [ ] Dado registros técnicos de controle de mensagens repetidas, quando passam 30 dias, então são apagados

### Exclusão a pedido

- [ ] Dado uma cliente que pede para apagar os dados, quando o agente recebe, então a conversa passa para o dono com esse motivo, e o agente não promete que já apagou
- [ ] Dado o dono que envia "#apagar <telefone>", quando o agente recebe, então mostra o nome da cliente e pede que ele confirme antes de apagar
- [ ] Dado a confirmação do dono, quando chega, então os dados são apagados na hora e ele recebe a confirmação
- [ ] Dado uma cliente com horário futuro, quando o dono pede para apagar, então o agente avisa do horário e não apaga até que ele seja cancelado ou passe
- [ ] Dado um telefone sem dados guardados, quando o dono pede para apagar, então o agente informa que não encontrou nada

### O que é apagado

- [ ] Dado uma exclusão, quando termina, então não restam nome, telefone, conversa nem mensagens pendentes da cliente no banco de dados
- [ ] Dado os horários passados que o agente criou na agenda, quando a exclusão termina, então perdem o nome e o telefone, mas continuam na agenda com o serviço e a data
- [ ] Dado os registros de auditoria da cliente, quando a exclusão termina, então perdem o telefone e o nome
- [ ] Dado uma cliente apagada que volta a escrever, quando o agente responde, então a trata como nova cliente

### Segurança da rotina

- [ ] Dado uma falha no meio da exclusão, quando a rotina roda de novo, então termina o que faltou
- [ ] Dado que a agenda não pode ser consultada, quando a rotina roda, então não apaga ninguém
- [ ] Dado que uma execução apagaria mais de 50 clientes, quando isso acontece, então ela para sem apagar e avisa o dono, porque pode ser um erro
- [ ] Dado uma exclusão, quando termina, então fica registrado só a data, o motivo (prazo ou pedido) e a quantidade, sem dados da cliente

## Entidades envolvidas

Cliente, Conversa, Agendamento, Log de auditoria (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O Google Calendar é a fonte da verdade da agenda: o último atendimento e os horários futuros vêm dele
- Dados de clientes protegidos conforme a LGPD
- O telefone do dono não é tratado como cliente
- Os próximos módulos (retoque, pacotes, encomendas) devem dizer, na própria spec, o que é apagado e o que impede a exclusão, como uma parcela em aberto

## Fora de escopo deste módulo

- Eventos que o dono criou à mão na agenda: o sistema não os altera; o dono apaga ou edita
- Mensagens que ficam nos celulares da cliente e do dono
- Entregar à cliente uma cópia dos dados dela (feito pelo dono, a pedido)

## Decisões tomadas no detalhamento

Propostas sujeitas à aprovação desta spec.

- O prazo é de 12 meses porque é o que a política publicada promete. Se o contador ou advogado do salão pedir outro prazo, mudar a política e a configuração juntas
- Os horários antigos ficam na agenda sem identificação, para o dono não perder o histórico de movimento
- Quem apaga a pedido é o dono, com confirmação, para evitar que alguém com o celular da cliente apague tudo por engano
- A cliente não recebe mensagem na exclusão automática

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
