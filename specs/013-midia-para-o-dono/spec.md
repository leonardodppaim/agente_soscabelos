# Spec: Fotos e áudios para o dono

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: Versão completa, etapa 1
- Depende de: Integração WhatsApp, Atendimento humano, Conversa humanizada
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Fazer o dono receber, no WhatsApp pessoal dele, as fotos, os áudios e os arquivos que as clientes mandam para o número do salão. Com o número só na API oficial, não existe um aplicativo onde ele possa vê-los.

## Histórias de usuário

- Como dono do salão, quero ver a foto de referência que a cliente mandou, para me preparar para o atendimento
- Como dono do salão, quero ouvir o áudio original quando a conversa passa para mim
- Como cliente, quero mandar uma foto e saber que a pessoa que vai me atender viu

## Critérios de aceitação

### O que é encaminhado

- [ ] Dado uma foto, um vídeo ou um documento de uma cliente, quando chega, então o dono recebe o arquivo, mesmo que o agente resolva o pedido pela legenda
- [ ] Dado um áudio que o agente entendeu, quando ele resolve o pedido sozinho, então o áudio não é encaminhado
- [ ] Dado uma conversa que passa para o dono, quando há áudios da cliente nessa conversa, então o dono recebe os áudios originais, na ordem, além da transcrição
- [ ] Dado uma conversa com humano, quando a cliente manda qualquer mídia, então o dono recebe o arquivo na hora
- [ ] Dado uma localização ou um contato, quando chega, então o dono recebe um link do mapa ou o nome e o telefone do contato
- [ ] Dado figurinhas e reações, quando chegam, então continuam ignoradas

### Como o dono recebe

- [ ] Dado um arquivo encaminhado, quando o dono recebe, então vê junto o nome e o telefone da cliente e a legenda ou a transcrição
- [ ] Dado uma foto que o agente resolveu sozinho, quando o dono recebe, então fica claro que é só para conhecimento e que ele não precisa responder
- [ ] Dado várias fotos em sequência, quando são encaminhadas, então chegam todas, na ordem em que foram enviadas
- [ ] Dado que o dono não escreve para o número do salão há mais de 24 horas, quando chega uma foto com a conversa passada para ele, então ele recebe o aviso por modelo aprovado e, quando responder qualquer mensagem, recebe os arquivos pendentes
- [ ] Dado arquivos pendentes, quando passam 7 dias sem o dono escrever, então são descartados e ele é informado, na próxima vez que escrever, de quais clientes eram

### Falhas

- [ ] Dado que um arquivo não pode ser baixado ou enviado, quando as novas tentativas acabam, então o dono recebe um texto com o nome e o telefone da cliente, avisando que o arquivo não chegou
- [ ] Dado uma falha ao encaminhar, quando ela acontece, então a resposta à cliente não atrasa nem deixa de sair
- [ ] Dado uma nova tentativa, quando parte dos arquivos já chegou ao dono, então só o que falta é enviado

### Privacidade

- [ ] Dado qualquer mídia, quando é tratada, então o arquivo não é guardado pelo sistema nem enviado ao Gemini
- [ ] Dado a política de privacidade, quando esta spec entra em produção, então ela informa que os arquivos são encaminhados ao responsável pelo salão

## Entidades envolvidas

Conversa, Cliente (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente não analisa o conteúdo de fotos, vídeos e documentos; quem avalia é o dono
- O agente nunca diz à cliente que o dono já viu o arquivo; diz apenas que foi encaminhado
- Mídia sem legenda continua passando a conversa para o dono (spec 006)

## Fora de escopo deste módulo

- O dono enviar fotos ou áudios à cliente pelo número do salão
- Guardar um histórico de fotos por cliente (avaliar no painel, com autorização da cliente)
- Reconhecimento de imagem por IA

## Decisões tomadas no detalhamento

Propostas sujeitas à aprovação desta spec.

- **Fotos vão sempre; áudios, só quando a conversa passa para o dono.** A foto costuma ser referência para o atendimento e a legenda não a substitui. O áudio que o agente entendeu já virou texto, e encaminhar todos encheria o WhatsApp do dono
- Fora das 24 horas, a foto que o agente resolveu sozinho não gera aviso: fica pendente e chega quando o dono escrever
- O sistema guarda só a referência do arquivo na Meta, que deixa de valer em 7 dias; por isso o prazo dos pendentes
- Cada arquivo enviado ao dono conta como uma mensagem do WhatsApp na cobrança da Meta

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
