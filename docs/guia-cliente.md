# Guia: instalar o agente nas contas do cliente

Para o Léo, na passagem do ambiente de testes (contas pessoais) para o salão do cliente.

## Decisão: criar tudo novo ou transferir?

**Recomendado: criar tudo novo nas contas do cliente.** O script de implantação monta o ambiente do zero e não há dados de teste que valha a pena levar.

| Peça | Criar do zero | Transferir | Recomendação |
|---|---|---|---|
| Google Cloud | Projeto novo, vazio | Possível: adicionar o cliente como proprietário, trocar o faturamento e sair. Leva junto conversas e clientes de teste | Criar |
| Chave do Gemini | Nova, na conta do cliente | A chave pertence ao projeto antigo | Criar |
| Agenda do Google | A agenda do próprio salão | A de testes tem horários fictícios | Criar |
| App e conta do WhatsApp (Meta) | No portfólio empresarial do cliente | Não encontrei um caminho oficial simples para trocar o dono da conta | Criar |
| Número | O número do salão | Os números de teste não servem para clientes | Usar o do salão |
| Modelo de lembrete | Criar e aprovar na conta nova | Pertence à conta antiga | Criar |
| Código | O mesmo repositório | — | Manter |

O ambiente atual continua existindo, como **ambiente de testes** para novas versões.

**Quem é dono do quê:** o cliente é dono das contas, paga e pode tirar o acesso do Léo. O Léo entra como convidado, com a própria conta. Ninguém compartilha senha.

## Antes de começar: combinar com o cliente

- [ ] **Qual número?** (ver passo 3; é a decisão mais importante)
- [ ] **Telefone pessoal do dono**, diferente do número do salão. É por ele que chegam os avisos e que se mandam os comandos (`#ajuda`)
- [ ] Nome do salão exatamente como aparece ao público (a Meta analisa o nome de exibição)
- [ ] CNPJ e documentos, se a Meta pedir a verificação da empresa
- [ ] Cartão para o Google Cloud e para o WhatsApp
- [ ] Serviços, durações, preços, horários e perguntas frequentes
- [ ] Antecedência de cancelamento (hoje 2 h) e do lembrete (hoje 24 h)
- [ ] Aceite do uso do Gemini gratuito: o Google pode usar o texto das mensagens, já sem nome e telefone, para melhorar produtos. A alternativa é o plano pago
- [ ] Contrato entre Léo e cliente: quem mantém, quem paga o quê e quem trata os dados (LGPD)

## Pendências do produto antes de atender clientes reais

Encontradas na revisão do código. A primeira é importante para a produção.

1. **Aviso ao dono depende de um modelo aprovado.** Fora da janela de 24 horas desde a última mensagem do dono, a Meta recusa texto livre (erro 131047). O agente usa então o modelo `aviso_dono` ([spec 012](../specs/012-conversa-humanizada/spec.md)), que precisa estar criado e aprovado (passo 4). Até lá, o dono precisa mandar `#agenda` todo dia.
2. **Sem alerta de falha.** Erros de envio só aparecem nos registros do Google Cloud.

## Passo 1 — Google Cloud (cliente e Léo juntos, na conta Google do salão)

1. Entre em <https://console.cloud.google.com> com a conta Google **do salão** e crie um projeto. Anote o **ID do projeto**.
2. Em **Faturamento**, vincule o cartão do cliente.
3. Em **Orçamentos e alertas**, crie um alerta de valor baixo (ex.: R$ 5) com e-mail para o cliente e para o Léo.
4. Em **IAM e administrador > IAM**, dê acesso à conta Google do Léo com o papel **Proprietário** durante a instalação. O convite precisa ser aceito por e-mail.
5. Em <https://aistudio.google.com/apikey>, com a conta do salão, crie a **chave do Gemini** nesse projeto.

## Passo 2 — Agenda

1. No Google Calendar da conta do salão, escolha a agenda que o agente vai usar.
2. Em **Integrar agenda**, copie o **ID da agenda**.
3. O compartilhamento com o agente é feito depois do passo 5, quando a conta de serviço já existe.
4. Confira os eventos existentes: todo evento bloqueia o horário, inclusive os pessoais.

## Passo 3 — Escolher o número do WhatsApp

| Opção | Como fica | Vantagens | Cuidados |
|---|---|---|---|
| **A. Número novo** (recomendada para começar) | Um chip só para o agente | Não mexe no WhatsApp atual; dá para voltar atrás | É preciso divulgar o número novo |
| **B. Número atual, só na API** | O número sai do aplicativo | As clientes mantêm o contato | Exige apagar a conta do aplicativo: **o histórico se perde**, e o salão deixa de usar o aplicativo nesse número |
| **C. Coexistência** | Aplicativo e agente no mesmo número | Mantém o histórico, e o dono vê as conversas | Pela documentação da Meta, só por um parceiro (Solution Partner ou Tech Provider). Pode ter mensalidade e exigir mudança no código |

Sugestão: comece pela **A** por algumas semanas e depois decida entre B e C. O número precisa receber SMS ou ligação para a verificação e não pode estar ativo em nenhum aplicativo do WhatsApp (opções A e B).

## Passo 4 — Meta e WhatsApp (nas contas do cliente)

1. O cliente entra em <https://business.facebook.com> e cria (ou usa) o **portfólio empresarial** do salão.
2. Em **Configurações > Pessoas**, ele adiciona o Léo com o próprio perfil e acesso de administrador durante a instalação.
3. Em <https://developers.facebook.com/apps>, crie um app com o caso de uso **WhatsApp**, vinculado ao portfólio **do salão** (não ao pessoal).
4. No **WhatsApp Manager > Números de telefone**, adicione o número do passo 3 com o nome real do salão e confirme o código por SMS ou ligação. **Não use** o número "+1 555" que a Meta oferece.
5. Espere a **aprovação do nome de exibição**. Sem ela, os envios são bloqueados (erro 131037, que já vimos nos testes).
6. Cadastre a **forma de pagamento** na conta do WhatsApp.
7. Crie o **usuário do sistema** no portfólio do salão, atribua o app e a conta do WhatsApp com controle total e gere o **token permanente** (validade "Nunca", permissões `whatsapp_business_messaging` e `whatsapp_business_management`).
8. Copie a **Chave secreta do app** (App Secret), o **Phone number ID** e o **WABA ID** do número do salão.
9. Crie os modelos `lembrete_agendamento`, `aviso_dono`, `aviso_horario`, `convite_retoque`, `lembrete_parcela` e `encomenda_chegou` e espere a aprovação. Os textos estão em [implantacao.md](implantacao.md), passo 4.

Os tokens vão direto para o script, nunca para conversas, e-mail ou repositório.

## Passo 5 — Dados do salão e implantação

1. Preencha `config/salao.yaml` com os dados reais, em um PR. O repositório é **público**: não coloque ali telefone pessoal nem outro dado que não possa ser visto por todos.
2. Abra o Cloud Shell com o projeto **do cliente** e rode:

   ```bash
   git clone https://github.com/leonardodppaim/agente_soscabelos.git
   ```

   ```bash
   cd ~/agente_soscabelos && PROJETO=ID-DO-PROJETO-DO-CLIENTE AMBIENTE=producao bash scripts/implantar.sh
   ```

3. Informe os dados dos passos 1 a 4 quando o script pedir. Confira o ID do projeto antes de confirmar, para não alterar o ambiente de testes.
4. Compartilhe a agenda com `agente-salao@ID-DO-PROJETO-DO-CLIENTE.iam.gserviceaccount.com`, com a permissão **Fazer alterações nos eventos**.

> **Sempre use `AMBIENTE=producao` ao reimplantar o cliente.** O script não guarda esse valor: sem ele, volta para `teste` e liga o simulador, que cria horários fictícios na agenda real.

## Passo 6 — Registrar o número

Um número real precisa ser registrado na API com um **PIN de 6 dígitos**. O registro também precisa ser refeito em até 14 dias depois da aprovação de um nome de exibição. Crie o PIN e guarde no cofre de senhas do cliente: ele será pedido em mudanças futuras.

```bash
bash -c '
read -rp "ID do projeto: " P </dev/tty; read -rp "Phone number ID: " F </dev/tty
read -rsp "PIN de 6 digitos: " PIN </dev/tty; echo
T="$(gcloud secrets versions access latest --secret=whatsapp-token --project "$P")"
G=https://graph.facebook.com/v24.0
api() { printf "Authorization: Bearer %s" "$T" | curl -s -H @- "$@"; echo; }
printf "{\"messaging_product\":\"whatsapp\",\"pin\":\"%s\"}" "$PIN" > ~/.pin.json
api -X POST -H "Content-Type: application/json" --data @"$HOME/.pin.json" "$G/$F/register"
rm -f ~/.pin.json
api "$G/$F?fields=display_phone_number,verified_name,name_status"'
```

O esperado é `{"success":true}` e `name_status` igual a `APPROVED`.

## Passo 7 — Webhook e publicação do app

1. Configure a URL de callback e o token de verificação que o script mostrou e ative o campo **messages**.
2. Em **Configurações do app > Básico**, preencha a política de privacidade (`<URL do serviço>/privacidade`) e a exclusão de dados (`<URL do serviço>/exclusao-de-dados`).
3. **Publique o app.**

## Passo 8 — Teste de aceite com o cliente

Faça com o celular do dono e outro no papel de cliente:

- [ ] `#ajuda` e `#agenda` respondem ao dono
- [ ] Uma foto com legenda e outra sem legenda chegam ao WhatsApp do dono
- [ ] `#painel` manda o link; o dono entra, confere serviços, preços e horários e marca um horário de teste
- [ ] Depois de marcar pela primeira vez, a cliente é perguntada sobre os convites; PARAR desliga
- [ ] O dono cadastra um pacote e a chave Pix, registra uma venda de teste, desconta uma sessão e marca uma parcela como paga
- [ ] O dono cadastra os produtos; uma cliente encomenda pela conversa; o dono marca comprada, chegou e entregue
- [ ] `#apagar <telefone>` pede confirmação e apaga os dados de uma cliente de teste
- [ ] Marcar, com o evento aparecendo na agenda com o nome certo
- [ ] Remarcar e cancelar, com a agenda mudando junto
- [ ] Pedir um horário já ocupado: o agente oferece outros
- [ ] Bloquear um horário na agenda: o agente não o oferece
- [ ] Perguntar preço e mandar um áudio
- [ ] Pedir uma pessoa: o dono recebe o aviso, usa `#responder` e `#devolver`
- [ ] Lembrete: marcar para daqui a cerca de 24 h e rodar a rotina (comando abaixo)
- [ ] `<URL do serviço>/simulador` responde "não encontrado"
- [ ] Apagar os horários de teste da agenda

```bash
gcloud scheduler jobs run lembretes --location us-central1 --project ID-DO-PROJETO-DO-CLIENTE
```

## Passo 9 — Entrada no ar

1. **Primeira semana, piloto:** divulgue para poucas clientes. O dono confere a agenda todos os dias.
2. Rode `PROJETO=ID-DO-PROJETO-DO-CLIENTE bash scripts/diagnosticar.sh` diariamente e procure falhas.
3. Sem problemas, divulgue para todas.

**Para desligar em uma emergência**, no app da Meta desative o campo **messages** do webhook. O agente para de receber, e a agenda continua intacta. Enquanto estiver desligado, as mensagens das clientes não são respondidas; avise-as por outro canal.

## Passo 10 — Entrega

- [ ] Treinar o dono: comandos, bloqueios na agenda e o que fazer quando uma conversa passa para ele
- [ ] Entregar ao cliente a lista de contas, sem senhas, e o PIN guardado no cofre dele
- [ ] Reduzir o acesso do Léo ao necessário para a manutenção
- [ ] Combinar como serão as atualizações: testar no ambiente de testes, aprovar e só então reimplantar no cliente
- [ ] No ambiente de testes, revogar tokens que não forem mais usados e apagar conversas e nomes de pessoas reais

## Custos mensais do cliente

- **Google Cloud e Gemini:** a expectativa é zero na camada gratuita, com alerta de orçamento.
- **WhatsApp:** desde 01/10/2026 a Meta cobra também as respostas comuns. Segundo a documentação, cada número tem **1.000 mensagens de serviço grátis por mês**; o excedente e os lembretes são pagos por mensagem. A referência para o Brasil é de cerca de US$ 0,0068. Confira a tabela atual antes de passar o valor ao cliente.
- **Exemplo:** 300 conversas com 6 respostas cada são 1.800 mensagens, ou 800 pagas, cerca de US$ 5,50, mais os lembretes.

## Fontes

As páginas da Meta e as do Google Cloud foram consultadas por busca em 29/12/2026, sem abrir o texto completo. Confira antes de decidir número e custos.

- [Preços de mensagens de serviço](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages/)
- [Migrar um número existente](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/migrate-existing-whatsapp-number-to-a-business-account)
- [Coexistência com o aplicativo](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users/)
- [Nome de exibição](https://developers.facebook.com/documentation/business-messaging/whatsapp/display-names)
- [Registro do número](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/registration)
- [Trocar o faturamento de um projeto do Google Cloud](https://docs.cloud.google.com/billing/docs/how-to/modify-project)
