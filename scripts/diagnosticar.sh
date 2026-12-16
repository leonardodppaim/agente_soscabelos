#!/usr/bin/env bash
# Diagnóstico do agente. Não mostra o valor de nenhuma chave.
#   PROJETO=meu-projeto bash scripts/diagnosticar.sh
set -uo pipefail
: "${PROJETO:?Defina PROJETO com o ID do projeto do Google Cloud}"
REGIAO="${REGIAO:-us-central1}"
SERVICO="agente-salao"
gcloud config set project "$PROJETO" >/dev/null 2>&1

URL="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format='value(status.url)')"
echo "Serviço: $URL"
echo -n "Saúde: "; curl -s "$URL/saude"; echo
echo "Webhook (verificação com token errado deve dar 403): $(curl -s -o /dev/null -w '%{http_code}' "$URL/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=x&hub.challenge=1")"

echo; echo "Segredos existentes:"
for s in whatsapp-token whatsapp-app-secret whatsapp-verify-token gemini-api-key tarefa-token; do
  if gcloud secrets describe "$s" >/dev/null 2>&1; then echo "  ok  $s"; else echo "  FALTA  $s"; fi
done

WABA_ID="$(gcloud run services describe "$SERVICO" --region "$REGIAO" --format=json \
  | python3 -c 'import json,sys
env=json.load(sys.stdin)["spec"]["template"]["spec"]["containers"][0].get("env",[])
print(next((e.get("value","") for e in env if e.get("name")=="WHATSAPP_WABA_ID"),""))')"
if [[ -n "$WABA_ID" ]]; then
  TOKEN_WA="$(gcloud secrets versions access latest --secret=whatsapp-token)"
  echo; echo "Apps inscritos na conta do WhatsApp (deve listar o seu app):"
  curl -s "https://graph.facebook.com/v24.0/$WABA_ID/subscribed_apps" -H "Authorization: Bearer $TOKEN_WA"; echo
  unset TOKEN_WA
fi

echo; echo "Últimas requisições e erros (2 horas):"
gcloud logging read "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"$SERVICO\"" \
  --freshness=2h --limit 40 \
  --format='value(timestamp,httpRequest.requestMethod,httpRequest.requestUrl,httpRequest.status,textPayload)'
