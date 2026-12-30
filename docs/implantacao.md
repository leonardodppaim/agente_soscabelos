# Implantação — o que só o Léo pode fazer

Tudo o que dava para fazer sem as suas contas já está no código. Estes passos precisam de você porque envolvem criar contas, cadastrar cartão e gerar chaves. Leva cerca de 1 hora. Nenhuma chave deve ser colada no chat nem no repositório: o script de implantação pede cada uma e guarda no Secret Manager.

Custo esperado: zero no Google (camada gratuita) e zero no WhatsApp enquanto usar o número de teste da Meta.

Áudios das clientes são transcritos pelo Google Cloud Speech-to-Text, que tem uma cota gratuita mensal pequena (confira o limite atual na página de preços). Passando dela, cada minuto é cobrado: o alerta de orçamento do passo 1 avisa. Se a transcrição falhar, o áudio vai para o dono, nada trava.

## 1. Google Cloud (15 min)

1. Entre em <https://console.cloud.google.com> com a conta Google que vai ser dona do projeto (pode ser a sua; o salão só precisa compartilhar a agenda).
2. Crie um projeto, por exemplo `agente-salao`, e anote o **ID do projeto**.
3. Em **Faturamento**, vincule uma conta de faturamento (pede cartão, mas o uso fica na camada gratuita).
4. Em **Faturamento > Orçamentos e alertas**, crie um orçamento de **R$ 1** com alerta por e-mail. Assim você fica sabendo se algo sair do gratuito.

## 2. Chave do Gemini (3 min)

1. Entre em <https://aistudio.google.com/apikey> com a mesma conta.
2. Clique em **Criar chave de API**, escolha o projeto do passo 1 e guarde a chave para o passo 5.
3. Mantenha o projeto sem faturamento ativado no AI Studio se quiser garantir só a camada gratuita do Gemini.

## 3. Agenda do salão (5 min)

1. Na conta Google do salão, abra o Google Calendar e crie uma agenda própria do salão, ou use a principal.
2. Em **Configurações da agenda > Compartilhar com pessoas específicas**, adicione `agente-salao@ID-DO-PROJETO.iam.gserviceaccount.com` com a permissão **Fazer alterações nos eventos**. Essa conta é criada pelo script do passo 5; se o Google recusar o e-mail, rode o script primeiro e volte aqui.
3. Em **Integrar agenda**, copie o **ID da agenda**.
4. Folgas, feriados e horários de balcão: o dono cria um evento normal nessa agenda; o agente não oferece aquele horário.

## 4. Meta e WhatsApp com número de teste (20 min)

1. Entre em <https://developers.facebook.com/apps>, clique em **Criar app**, escolha o caso de uso **WhatsApp** (tipo Empresa) e conclua. A Meta cria um **número de teste** grátis.
2. Em **WhatsApp > Configuração da API**:
   - anote o **Phone number ID** (identificação do número de telefone);
   - em **Para**, adicione e verifique até 5 números que vão testar (o seu, o do dono do salão). O número de teste só manda mensagens para eles.
3. Em **Configurações do app > Básico**, copie a **Chave secreta do app** (App Secret).
4. Token permanente: em <https://business.facebook.com/settings/system-users>, crie um **usuário do sistema** administrador, clique em **Atribuir ativos** e dê controle total do app e da conta do WhatsApp. Depois clique em **Gerar token**, escolha o app e marque `whatsapp_business_messaging` e `whatsapp_business_management`. Guarde o token (o token temporário da tela de configuração expira em 24 horas).
5. Modelo de lembrete: em **WhatsApp Manager > Modelos de mensagem**, crie:
   - Nome: `lembrete_agendamento`
   - Categoria: **Utilidade**; idioma: **Português (BR)**
   - Corpo: `Olá, {{1}}! Lembrete do seu horário de {{2}} em {{3}}, às {{4}}. Você confirma? Responda SIM para confirmar ou NÃO para remarcar ou cancelar.`
   - Exemplos: `Maria`, `Corte`, `quarta-feira, 13 de janeiro`, `10:00`
6. Modelo de aviso ao dono, usado quando ele está há mais de 24 horas sem escrever para o número (sem ele, o aviso não chega nesse caso). Crie:
   - Nome: `aviso_dono`
   - Categoria: **Utilidade**; idioma: **Português (BR)**
   - Corpo: `Uma cliente precisa de você no WhatsApp do salão. Cliente: {{1}}. Telefone: {{2}}. Motivo: {{3}}. Responda esta mensagem com #ajuda para ver os comandos.`
   - Exemplos: `Maria`, `5511999999999`, `a cliente pediu para falar com uma pessoa`
7. Modelo de aviso à cliente, usado quando o dono remarca ou cancela pelo painel e ela está há mais de 24 horas sem escrever. Crie:
   - Nome: `aviso_horario`
   - Categoria: **Utilidade**; idioma: **Português (BR)**
   - Corpo: `Olá, {{1}}! Seu horário de {{2}} {{3}}. Se precisar de algo, é só responder esta mensagem.`
   - Exemplos: `Maria`, `Corte`, `foi remarcado para sexta-feira, 8 de janeiro, às 15:00`
8. Convite de retoque (spec 015), só para quem autorizou. Crie:
   - Nome: `convite_retoque`
   - Categoria: **Marketing**; idioma: **Português (BR)**
   - Corpo: `Olá, {{1}}! Está chegando a hora do retoque de {{2}}. Quer marcar um horário? Responda SIM que eu mostro os horários livres. Para não receber mais convites, responda PARAR.`
   - Exemplos: `Maria`, `Coloração`
9. Lembrete de parcela (spec 016). Crie:
   - Nome: `lembrete_parcela`
   - Categoria: **Utilidade**; idioma: **Português (BR)**
   - Corpo: `Olá, {{1}}! Passando para lembrar com carinho: a parcela de {{2}} do pacote {{3}} vence em {{4}}. A chave Pix do salão é {{5}}. Se já pagou, pode desconsiderar.`
   - Exemplos: `Maria`, `R$ 100,00`, `Cronograma capilar`, `sexta-feira, 8 de janeiro`, `pix@exemplo.com`
10. Encomenda chegou (spec 017). Crie:
   - Nome: `encomenda_chegou`
   - Categoria: **Utilidade**; idioma: **Português (BR)**
   - Corpo: `Olá, {{1}}! Boa notícia: sua encomenda chegou. Produto: {{2}}. É só passar no salão para retirar. Se precisar de algo, responda esta mensagem.`
   - Exemplos: `Maria`, `1 × Shampoo Hidratante (300 ml)`

## 5. Implantar (15 min, no navegador)

1. Abra o Cloud Shell: <https://shell.cloud.google.com> (já tem `gcloud` e `git`).
2. Rode:
   ```bash
   git clone https://github.com/leonardodppaim/agente_soscabelos.git
   cd agente_soscabelos
   PROJETO=ID-DO-PROJETO bash scripts/implantar.sh
   ```
3. O script ativa as APIs, cria o Firestore, a conta de serviço, os segredos, publica no Cloud Run e cria as rotinas de lembretes e de limpeza de dados antigos. Ele vai pedir: token do WhatsApp, App Secret, chave do Gemini, Phone number ID, ID da agenda, telefone do dono e ID da conta do WhatsApp Business (WABA ID).
4. No fim, ele mostra a **URL de callback** e o **token de verificação**.

## 6. Ligar o webhook e publicar o app (10 min)

1. No app da Meta, em **Conectar no WhatsApp > Configuração básica > Etapa 2 > Configurar webhooks**, cole a **URL de callback** (`<URL do serviço>/webhook/whatsapp`) e o **token de verificação** que o script mostrou e clique em **Verificar e salvar**.
2. Na lista de campos do webhook que aparece, ative **messages**.
3. Publique o app: sem isso a Meta só entrega os webhooks de teste do painel. Em **Configurações do app > Básico**, preencha:
   - **URL da Política de Privacidade:** `<URL do serviço>/privacidade`
   - **URL de instruções de exclusão de dados:** `<URL do serviço>/exclusao-de-dados`
   - categoria e ícone do app
   Depois, ative **Publicado** (ou clique em **Publique seu app**).
4. Mande "oi" de um dos números verificados para o número de teste. O agente deve responder.

Se não responder, rode `PROJETO=ID-DO-PROJETO bash scripts/diagnosticar.sh` e veja o que aparece. O script de implantação já inscreve a conta do WhatsApp no app (`subscribed_apps`), desde que você informe o **ID da conta do WhatsApp Business**, que aparece em Configuração da API.

### Comandos úteis no Cloud Shell

```bash
gcloud config set project ID-DO-PROJETO     # sempre antes dos comandos abaixo
gcloud run services describe agente-salao --region us-central1 --format='value(status.url)'
gcloud secrets versions access latest --secret=whatsapp-verify-token
gcloud run services logs read agente-salao --region us-central1 --limit 50
```

Para republicar depois de uma mudança no código:

```bash
cd ~/agente_soscabelos && git pull
PROJETO=ID-DO-PROJETO bash scripts/implantar.sh   # Enter mantém os valores atuais
```

## Simulador web (para testar sem WhatsApp)

O serviço tem uma página onde dá para conversar com o agente como se fosse uma cliente, pelo navegador do celular ou do computador ([spec 009](../specs/009-simulador-web/spec.md)).

- O link aparece no fim do script de implantação: `<URL do serviço>/simulador?chave=...`. Quem não tiver a chave não entra.
- Cada pessoa que abre o link recebe cinco clientes fictícias e um dono fictício. Nenhuma mensagem sai pelo WhatsApp.
- Os horários marcados entram de verdade na agenda configurada em `GOOGLE_CALENDAR_ID`. Use o simulador só enquanto essa agenda for de testes.
- Horários de outras pessoas aparecem só como "ocupado", sem nome.
- Com `AMBIENTE=producao` o simulador fica desligado.

Para ver o link de novo:

```bash
URL="$(gcloud run services describe agente-salao --region us-central1 --format='value(status.url)')"
echo "$URL/simulador?chave=$(gcloud secrets versions access latest --secret=simulador-chave)"
```

Para trocar a chave (o link antigo para de funcionar), apague o segredo e rode o script de novo:

```bash
gcloud secrets delete simulador-chave
PROJETO=ID-DO-PROJETO bash scripts/implantar.sh
```

## 7. Ajustar o salão

Edite `config/salao.yaml` (nome, serviços, durações, preços e horários) e rode o passo 5 de novo para publicar. O telefone do dono não fica no arquivo: vem do script.

Atendimento simultâneo: o dono ajusta pelo WhatsApp, sem reimplantar, mandando do telefone dele para o número do salão:
- `#servicos` mostra cada serviço e quantos clientes aceita ao mesmo tempo;
- `#simultaneo coloracao 2` libera até 2 clientes ao mesmo tempo na coloração;
- `#simultaneo coloracao 1` volta para um por vez.

Depois da primeira mudança pelo WhatsApp, a configuração gravada no Firestore passa a valer no lugar do arquivo.

## Depois: produção com o número do salão

Quando os testes estiverem bons:
1. Na Meta, verifique o negócio e adicione o número oficial do salão à conta do WhatsApp (o número sai do app comum, a menos que se use a coexistência com o app WhatsApp Business).
2. Cadastre uma forma de pagamento na conta do WhatsApp (cerca de US$ 0,0068 por mensagem enviada no Brasil).
3. Troque o Phone number ID rodando o passo 5 de novo com `AMBIENTE=producao`.
