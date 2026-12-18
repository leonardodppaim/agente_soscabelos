# Spec: Integração WhatsApp

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: —
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Receber as mensagens dos clientes pela API oficial do WhatsApp (Meta Cloud API) e enviar respostas e modelos de mensagem. Desenvolvimento com o número de teste gratuito da Meta.

## Histórias de usuário

- Como cliente, quero conversar com o salão pelo WhatsApp
- Como dev, quero testar tudo de graça com o número de teste da Meta antes de usar o número do salão

## Critérios de aceitação

- [ ] Dado a verificação do webhook pela Meta com o token certo, quando ela chega, então o desafio é devolvido
- [ ] Dado uma mensagem de texto recebida com assinatura válida, quando o webhook chega, então ela é repassada ao agente e o webhook responde 200
- [ ] Dado um webhook com assinatura inválida, quando ele chega, então é recusado com 401 e registrado no log
- [ ] Dado a mesma mensagem entregue duas vezes pela Meta, quando o webhook chega, então ela é processada uma vez só
- [ ] Dado um áudio da cliente, quando chega, então ele é transcrito e tratado como se ela tivesse escrito aquele texto
- [ ] Dado um áudio que não pôde ser transcrito, ou cuja transcrição ficou ruim (vazia ou com baixa confiança), quando chega, então a conversa passa para o dono, que recebe o motivo e o que foi possível transcrever
- [ ] Dado um áudio transcrito que o agente não entende, quando chega, então a conversa passa para o dono na hora, com a transcrição
- [ ] Dado uma foto, vídeo ou documento com legenda, quando chega, então a legenda é tratada como texto
- [ ] Dado uma foto, vídeo, documento ou outra mensagem sem texto e sem legenda, quando chega, então a conversa passa para o dono, e a cliente é avisada de que o responsável vai responder
- [ ] Dado uma figurinha ou uma reação (emoji em cima de uma mensagem), quando chega, então o agente não responde nem chama o dono
- [ ] Dado qualquer mensagem que não é texto, quando chega, então o agente nunca pede à cliente para escrever em texto
- [ ] Dado qualquer pessoa, quando abre `/privacidade` (ou `/exclusao-de-dados`), então vê a política de privacidade do salão conforme a LGPD, com como pedir a exclusão dos dados (exigida pela Meta para publicar o app)
- [ ] Dado um lembrete a enviar fora da janela de 24 horas, quando ele é enviado, então usa um modelo de mensagem aprovado

## Entidades envolvidas

Conversa, Cliente (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Webhooks validados por assinatura (X-Hub-Signature-256)
- Fora da janela de 24 horas, só modelos aprovados
- Nunca enviar mensagens reais para clientes fora do ambiente de produção aprovado
- O áudio vai só para o serviço de transcrição, nunca para o modelo de IA; o modelo recebe a transcrição já sem nome e telefone, como qualquer texto
- O áudio não é guardado: é baixado, transcrito e descartado; a transcrição não vai para o log
- Imagens e vídeos não são interpretados por IA; o dono vê a mídia no WhatsApp do salão

## Fora de escopo deste módulo

- Interpretar o conteúdo de fotos e vídeos (por exemplo, reconhecer um corte numa foto)
- Botões interativos (podem vir depois)
- Marketing

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- Cliente identificado pelo telefone (`wa_id`); quando a Meta mandar só o identificador de usuário (usuários com nome de usuário), ele é usado no lugar
- Retenção dos dados declarada na política: até 12 meses após o último atendimento (valor proposto; ajustar com o cliente)
- Modelo de lembrete: `lembrete_agendamento`, em português, com nome, serviço, data e hora
- Transcrição pelo Google Cloud Speech-to-Text, em português do Brasil. Áudios com mais de 1 minuto não são transcritos (limite do reconhecimento síncrono) e passam para o dono
- Transcrição ruim: vazia ou, quando o serviço informa a confiança, abaixo de 0,6 (configurável)
- Figurinhas e reações costumam encerrar a conversa ("obrigada" com emoji); por isso não chamam o dono
- Pedido aprovado pelo Léo em 2026-12-18: o agente não pede para a cliente escrever; se não conseguir entender o áudio, avisa o dono

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
