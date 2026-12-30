# Plano técnico: Fotos e áudios para o dono

## Checagem da constituição

- [x] LGPD: só a referência do arquivo é guardada; o conteúdo passa pela memória e não vai para o Gemini
- [x] Na dúvida, passa para um humano: mídia sem legenda continua indo para o dono

## Como funciona

- `Conversa.midias` guarda as referências (até 20) da conversa atual. Fotos, vídeos e documentos saem ao fim de cada resposta; áudios ficam até a conversa passar para o dono ou expirar
- Com a janela de 24 horas fechada, a referência vai para `midias_pendentes`. Quando o dono escreve, o `Atendente` entrega as pendentes e avisa das que passaram de 7 dias
- `MetaCloudAPI.encaminhar_midia` baixa o arquivo, sobe de novo e envia pelo novo id. O limite é de 32 MB, por causa da memória do serviço
- O envio usa a caixa de saída da spec 012: a resposta à cliente sai primeiro, e só o que falhou é repetido. Na última tentativa, o dono recebe um texto
- Localização vira link do mapa e contato vira texto, só no aviso ao dono

## Riscos

- Se o serviço cair logo depois de guardar as saídas, uma mídia pendente pode chegar duas vezes ao dono
