# Spec: Atendimento humano

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: Integração WhatsApp
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Passar a conversa para o dono quando o agente não deve ou não consegue resolver, e devolver ao agente depois.

## Histórias de usuário

- Como dono do salão, quero assumir a conversa quando o agente não souber responder
- Como cliente, quero poder pedir para falar com uma pessoa
- Como dono do salão, quero marcar clientes do balcão direto no Google Calendar

## Critérios de aceitação

- [ ] Dado um cliente que pede para falar com uma pessoa, quando o agente responde, então avisa que o dono vai responder e a conversa passa para humano
- [ ] Dado uma conversa passada para humano, quando isso acontece, então o dono recebe no WhatsApp dele um aviso com o telefone do cliente e o motivo
- [ ] Dado uma conversa com humano, quando o cliente manda nova mensagem, então o agente não responde
- [ ] Dado uma conversa com humano, quando o cliente manda áudio ou mídia, então o dono recebe a transcrição do áudio ou a legenda, ou um aviso do tipo de mídia
- [ ] Dado um áudio que o agente não conseguiu transcrever ou entender, ou uma mídia sem legenda, quando chega, então a conversa passa para o dono com esse motivo (ver spec 003)
- [ ] Dado o dono que envia "#devolver <telefone>", quando o agente recebe, então a conversa volta para o agente
- [ ] Dado uma conversa com humano sem mensagens há 12 horas, quando o cliente escreve de novo, então volta para o agente
- [ ] Dado o dono que envia "#responder <telefone>: <texto>", quando o agente recebe, então o texto é enviado ao cliente em nome do salão
- [ ] Dado o dono que envia "#ajuda", quando o agente recebe, então responde com a lista de comandos

## Entidades envolvidas

Conversa (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Na dúvida, o agente passa para um humano
- O dono responde pelo próprio WhatsApp Business do salão ou pelo telefone dele

## Fora de escopo deste módulo

- Caixa de entrada compartilhada ou painel (Versão 1.1)

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- Comandos do dono, enviados do telefone pessoal dele para o número do salão: `#assumir <telefone>`, `#devolver <telefone>`, `#responder <telefone>: <texto>`, `#agenda` (horários de hoje e amanhã), `#marcar <telefone> <nome>: <pedido>`, `#servicos`, `#simultaneo <serviço> <número>`, `#ajuda`
- Com o número do salão na API oficial, o dono responde pelos comandos acima. A Meta oferece a coexistência (app WhatsApp Business e API no mesmo número), que pode substituir o `#responder` depois
- Agendamentos de balcão: o dono cria o evento direto no Google Calendar; o sistema respeita, como qualquer evento

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
