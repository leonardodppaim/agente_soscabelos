# Spec: Configuração do salão

- Status: Em revisão (mudança de atendimento simultâneo aguardando aprovação)
- Prioridade: MVP
- Depende de: —
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Guardar os dados fixos do salão que o agente usa para oferecer horários: serviços com duração e preço, horário de funcionamento por dia da semana, folgas e bloqueios, telefone do dono e regras de antecedência.

## Histórias de usuário

- Como dono do salão, quero cadastrar serviços com duração e preço para que o agente ofereça só o que o salão faz
- Como dono do salão, quero definir o horário de funcionamento de cada dia da semana e os dias fechados
- Como dono do salão, quero bloquear um período (folga, feriado) sem precisar mexer em cada horário
- Como dev, quero carregar a configuração inicial a partir de um arquivo, sem painel
- Como dono do salão, quero liberar atendimento simultâneo em serviços com tempo de espera e definir quantos clientes atendo ao mesmo tempo, podendo mudar isso a qualquer momento pelo WhatsApp

## Critérios de aceitação

- [ ] Dado um serviço "Corte" de 45 minutos, quando o agente calcula horários, então cada opção tem 45 minutos
- [ ] Dado o salão fechado às segundas, quando um cliente pede uma segunda, então nenhum horário daquela segunda é oferecido
- [ ] Dado um bloqueio criado como evento no Google Calendar, quando o agente calcula horários, então o período bloqueado não é oferecido
- [ ] Dado um arquivo de configuração inicial válido, quando o comando de carga roda, então serviços e horários ficam disponíveis para o agente
- [ ] Dado um serviço sem configuração de simultâneo, quando ele é lido, então o máximo é 1 (um cliente por vez)
- [ ] Dado o dono que envia "#simultaneo coloracao 2", quando o agente recebe, então Coloração passa a aceitar até 2 clientes ao mesmo tempo, sem reimplantar, e a mudança continua valendo depois de reiniciar o serviço
- [ ] Dado o dono que envia "#servicos", quando o agente recebe, então responde com cada serviço, duração e máximo simultâneo
- [ ] Dado um arquivo com serviço sem duração, quando o comando de carga roda, então a carga é recusada com mensagem clara

## Entidades envolvidas

Serviço, Configuração do salão (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Respeitar o horário de funcionamento, as folgas e os bloqueios
- A duração do evento é a duração do serviço
- Horários são oferecidos em intervalos de 15 minutos
- Fuso horário fixo: America/Sao_Paulo

## Fora de escopo deste módulo

- Painel web para editar a configuração (Versão 1.1)
- Mais de um profissional ou mais de um local

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- Folgas e bloqueios são feitos criando um evento no Google Calendar do salão (o dono já sabe usar); não há cadastro separado
- A configuração inicial vem de um arquivo YAML versionado (sem dados pessoais) e é gravada no Firestore
- Antecedência mínima para marcar: 1 hora; horizonte máximo: 30 dias
- Atendimento simultâneo é configurado por serviço (`max_simultaneos`, de 1 a 10, padrão 1). O dono ajusta pelo comando `#simultaneo <serviço> <número>`; a mudança fica gravada no Firestore e vale na hora
- Depois da primeira edição pelo WhatsApp, a configuração gravada no Firestore passa a valer no lugar do arquivo

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
