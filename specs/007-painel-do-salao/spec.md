# Spec: Painel do salão

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: Versão completa, etapa 2
- Depende de: Configuração do salão, Integração Google Calendar, Atendimento humano, Exclusão de dados
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Dar ao dono uma página, feita para o celular, onde ele vê a agenda, cuida das clientes e muda serviços e horários sem depender do Léo. É a base dos módulos de retoque, pacotes e encomendas.

## Histórias de usuário

- Como dono do salão, quero ver a agenda do dia e marcar, remarcar ou cancelar rapidamente
- Como dono do salão, quero mudar preços, serviços e horários sozinho
- Como dono do salão, quero ver quem está esperando uma resposta minha
- Como dono do salão, quero registrar quais clientes aceitam receber convites do salão

## Critérios de aceitação

### Entrar

- [ ] Dado o dono que envia "#painel" pelo WhatsApp dele, quando o agente recebe, então responde com um link de acesso que vale 10 minutos e só pode ser usado uma vez
- [ ] Dado o link aberto, quando o dono confirma a entrada, então o aparelho fica conectado por 30 dias
- [ ] Dado um link vencido ou já usado, quando alguém abre, então não entra e vê como pedir outro
- [ ] Dado outra pessoa que envia "#painel", quando o agente recebe, então não envia link
- [ ] Dado o dono que escolhe "sair de todos os aparelhos", quando confirma, então todos os acessos param de valer

### Agenda

- [ ] Dado o painel aberto, quando o dono entra, então vê os horários de hoje e pode mudar de dia
- [ ] Dado um horário livre, quando o dono marca para uma cliente, então o evento aparece na agenda do Google e a cliente passa a receber o lembrete
- [ ] Dado um horário que passaria do limite de clientes do serviço, quando o dono tenta marcar, então o painel avisa e não marca
- [ ] Dado um horário marcado, quando o dono remarca ou cancela, então o painel pergunta se deve avisar a cliente
- [ ] Dado um evento criado à mão no Google, quando o dono vê a agenda, então ele aparece, mas só é editado no Google
- [ ] Dado que a agenda do Google não responde, quando o dono abre o painel, então vê um aviso de erro, nunca uma agenda vazia

### Clientes

- [ ] Dado a lista de clientes, quando o dono busca por nome ou telefone, então encontra a cliente e vê os horários passados e futuros
- [ ] Dado uma cliente, quando o dono corrige o nome ou cadastra uma cliente nova, então o agente passa a usar esse cadastro
- [ ] Dado uma cliente, quando o dono registra que ela aceita ou não receber convites, então ficam guardadas a escolha e a data
- [ ] Dado uma cliente sem escolha registrada, quando o sistema consulta, então vale como "não aceita"
- [ ] Dado uma cliente, quando o dono pede para apagar os dados, então valem as regras da spec 014, com confirmação

### Serviços e horários

- [ ] Dado um serviço, quando o dono muda nome, preço, duração, descrição ou clientes ao mesmo tempo, então o agente usa o novo valor já na próxima resposta
- [ ] Dado um serviço que sai do cadastro, quando há horários futuros dele, então os horários continuam e o painel avisa quantos são
- [ ] Dado os dias e horários de atendimento, quando o dono muda, então o agente só oferece horários dentro deles
- [ ] Dado as perguntas frequentes, quando o dono cria, muda ou apaga uma, então o agente responde com a versão atual
- [ ] Dado um valor inválido, quando o dono salva, então nada muda e o painel mostra o que corrigir

### Conversas

- [ ] Dado conversas passadas para o dono, quando ele abre o painel, então vê a lista com nome, telefone, motivo e há quanto tempo esperam
- [ ] Dado uma conversa da lista, quando o dono a devolve, então o agente volta a atender

### Privacidade

- [ ] Dado alguém sem acesso, quando tenta abrir qualquer página ou dado do painel, então não vê nada
- [ ] Dado uma mudança feita pelo painel, quando é salva, então fica registrado o que mudou e quando

## Entidades envolvidas

Agendamento, Cliente (ganha a escolha sobre convites), Serviço, Pergunta frequente, Configuração do salão, Conversa (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O Google Calendar é a fonte da verdade da agenda
- Nunca marcar mais clientes no mesmo horário do que o serviço permite
- Dados de clientes protegidos conforme a LGPD

## Fora de escopo deste módulo

- Ler e responder conversas pelo painel (continua pelo WhatsApp do dono)
- Mais de um usuário ou níveis de acesso
- Pacotes, parcelas, produtos e encomendas: cada um terá a própria spec e a própria tela
- Relatórios (spec 008)

## Decisões tomadas no detalhamento

Propostas sujeitas à aprovação desta spec.

- **Entrada por link no WhatsApp do dono, sem senha.** Não há senha para esquecer nem conta para criar, e só quem está com o celular dele recebe o link
- Só o dono acessa. Na manutenção, o Léo usa o ambiente de testes, onde o telefone do dono é o dele
- Depois da primeira mudança pelo painel, o cadastro do painel vale mais do que o arquivo de configuração do projeto
- A autorização para convites é da cliente; o dono só registra o que ela respondeu. O agente passar a perguntar isso na conversa fica para a spec do retoque
- O painel é uma página na internet, sem aplicativo para instalar

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
