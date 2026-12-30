#!/usr/bin/env bash
# Implanta o agente no Google Cloud (Cloud Run + Firestore + Secret Manager + Cloud Scheduler).
# Rode no Cloud Shell (https://shell.cloud.google.com), na raiz do repositório:
#   PROJETO=meu-projeto bash scripts/implantar.sh
# Pode rodar de novo quantas vezes quiser: ele só cria o que falta e atualiza o resto.
set -euo pipefail

: "${PROJETO:?Defina PROJETO com o ID do projeto do Google Cloud}"
REGIAO="${REGIAO:-us-central1}"
SERVICO="agente-salao"
SA="agente-salao@${PROJETO}.iam.gserviceaccount.com"

gcloud config set project "$PROJETO" >/dev/null
echo "==> Ativando APIs"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com firestore.googleapis.com secretmanager.googleapis.com \
  cloudscheduler.googleapis.com calendar-json.googleapis.com speech.googleapis.com \
  cloudtasks.googleapis.com

echo "==> Firestore"
if ! gcloud firestore databases describe --database="(default)" >/dev/null 2>&1; then
  gcloud firestore databases create --database="(default)" --location=nam5 --type=firestore-native
fi

echo "==> Conta de serviço"
if ! gcloud iam service-accounts describe "$SA" >/dev/null 2>&1; then
  gcloud iam service-accounts create agente-salao --display-name="Agente do salão"
fi
for papel in roles/datastore.user roles/secretmanager.secretAccessor roles/speech.client \
  roles/cloudtasks.enqueuer; do
  gcloud projects add-iam-policy-binding "$PROJETO" --member="serviceAccount:$SA" \
    --role="$papel" --condition=None >/dev/null
done

echo "==> Fila de respostas (espera de alguns segundos antes de responder)"
# --max-attempts igual a MAX_TENTATIVAS em src/agente_salao/tarefas.py
OPCOES_FILA=(--location "$REGIAO" --max-attempts=5 --min-backoff=5s --max-backoff=30s)
if gcloud tasks queues describe respostas --location "$REGIAO" >/dev/null 2>&1; then
  gcloud tasks queues update respostas "${OPCOES_FILA[@]}" >/dev/null
else
  gcloud tasks queues create respostas "${OPCOES_FILA[@]}" >/dev/null
fi
NUMERO_PROJETO="$(gcloud projects describe "$PROJETO" --format='value(projectNumber)')"
URL_SERVICO="https://${SERVICO}-${NUMERO_PROJETO}.${REGIAO}.run.app"

segredo_existe() { gcloud secrets describe "$1" >/dev/null 2>&1; }
gravar_segredo() {  # nome valor
  if segredo_existe "$1"; then
    printf %s "$2" | gcloud secrets versions add "$1" --data-file=- >/dev/null
  else
    printf %s "$2" | gcloud secrets create "$1" --data-file=- --replication-policy=automatic >/dev/null
  fi
}
pedir_segredo() {  # nome pergunta
  local valor
  if segredo_existe "$1"; then
    read -rsp "$2 (Enter para manter o atual): " valor; echo
  else
    read -rsp "$2: " valor; echo
  fi
  if [[ -n "$valor" ]]; then gravar_segredo "$1" "$valor"; fi
}

echo "==> Segredos (o que você digitar não aparece na tela)"
pedir_segredo whatsapp-token "Token permanente do WhatsApp (usuário do sistema)"
pedir_segredo whatsapp-app-secret "Chave secreta do app da Meta (App Secret)"
pedir_segredo gemini-api-key "Chave da Gemini API"
segredo_existe whatsapp-verify-token || gravar_segredo whatsapp-verify-token "$(openssl rand -hex 16)"
segredo_existe tarefa-token || gravar_segredo tarefa-token "$(openssl rand -hex 24)"
segredo_existe simulador-chave || gravar_segredo simulador-chave "$(openssl rand -hex 16)"

# Ao reimplantar, os valores atuais viram padrão: basta apertar Enter.
ATUAL="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format=json 2>/dev/null || true)"
valor_atual() {
  python3 -c 'import json,sys
d=json.loads(sys.argv[1] or "{}")
env=d.get("spec",{}).get("template",{}).get("spec",{}).get("containers",[{}])[0].get("env",[])
print(next((e.get("value","") for e in env if e.get("name")==sys.argv[2]),""))' "$ATUAL" "$1"
}
perguntar() {  # variavel_env pergunta
  local atual valor
  atual="$(valor_atual "$1")"
  read -rp "$2${atual:+ [$atual]}: " valor
  printf %s "${valor:-$atual}"
}
PHONE_ID="$(perguntar WHATSAPP_PHONE_NUMBER_ID "ID do número de telefone do WhatsApp (Phone number ID)")"
CAL_ID="$(perguntar GOOGLE_CALENDAR_ID "ID da agenda do Google do salão")"
DONO="$(perguntar TELEFONE_DONO "Telefone do dono, só dígitos com 55 e DDD (ex.: 5511999999999)")"
WABA_ID="$(perguntar WHATSAPP_WABA_ID "ID da conta do WhatsApp Business (WABA ID)")"
AMBIENTE="${AMBIENTE:-teste}"

echo "==> Implantando no Cloud Run (leva alguns minutos)"
gcloud run deploy "$SERVICO" --source . --region "$REGIAO" --service-account "$SA" \
  --allow-unauthenticated --max-instances 1 --memory 512Mi \
  --set-env-vars "AMBIENTE=$AMBIENTE,CALENDARIO=google,CANAL=meta,INTERPRETADOR=gemini,TRANSCRITOR=google,ARMAZENAMENTO=firestore,FIRESTORE_PROJETO=$PROJETO,GOOGLE_CALENDAR_ID=$CAL_ID,WHATSAPP_PHONE_NUMBER_ID=$PHONE_ID,TELEFONE_DONO=$DONO,WHATSAPP_WABA_ID=$WABA_ID,AGENDADOR=cloudtasks,TAREFAS_REGIAO=$REGIAO,URL_SERVICO=$URL_SERVICO" \
  --set-secrets "WHATSAPP_TOKEN=whatsapp-token:latest,WHATSAPP_APP_SECRET=whatsapp-app-secret:latest,WHATSAPP_VERIFY_TOKEN=whatsapp-verify-token:latest,GEMINI_API_KEY=gemini-api-key:latest,TAREFA_TOKEN=tarefa-token:latest,SIMULADOR_CHAVE=simulador-chave:latest"

echo "==> Inscrevendo a conta do WhatsApp no app (sem isso a Meta não envia as mensagens)"
if [[ -n "$WABA_ID" ]]; then
  TOKEN_WA="$(gcloud secrets versions access latest --secret=whatsapp-token)"
  curl -s -X POST "https://graph.facebook.com/v24.0/$WABA_ID/subscribed_apps" \
    -H "Authorization: Bearer $TOKEN_WA"; echo
  unset TOKEN_WA
else
  echo "  WABA ID não informado: inscrição pulada."
fi

URL="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format='value(status.url)')"
TAREFA="$(gcloud secrets versions access latest --secret=tarefa-token)"

criar_rotina() {  # nome horario
  local acao=create cabecalho=(--headers "X-Tarefa-Token=$TAREFA")
  if gcloud scheduler jobs describe "$1" --location "$REGIAO" >/dev/null 2>&1; then
    acao=update
    cabecalho=(--update-headers "X-Tarefa-Token=$TAREFA")
  fi
  gcloud scheduler jobs "$acao" http "$1" --location "$REGIAO" --schedule "$2" \
    --time-zone "America/Sao_Paulo" --uri "$URL/tarefas/$1" --http-method POST \
    "${cabecalho[@]}" >/dev/null
}
echo "==> Rotinas: lembretes (de hora em hora) e limpeza de dados antigos (de madrugada)"
criar_rotina lembretes "0 * * * *"
criar_rotina limpeza "17 3 * * *"
# Convites de retoque e outros avisos. O Cloud Scheduler tem 3 rotinas grátis por conta.
criar_rotina avisos "10 9-18 * * *"

echo
echo "Pronto! Agora, no painel da Meta (WhatsApp > Configuração > Webhook):"
echo "  URL de callback:      $URL/webhook/whatsapp"
echo "  Token de verificação: $(gcloud secrets versions access latest --secret=whatsapp-verify-token)"
echo "  Depois, assine o campo 'messages'."
echo
echo "Política de privacidade (para publicar o app na Meta): $URL/privacidade"
echo
if [[ "$AMBIENTE" == "producao" ]]; then
  echo "Simulador web: desligado em produção."
else
  echo "Simulador web (mande este link para testar pelo navegador; ele usa a agenda configurada):"
  echo "  $URL/simulador?chave=$(gcloud secrets versions access latest --secret=simulador-chave)"
fi
