# ---- fill these in ----
CLIENT_ID="..."
CLIENT_SECRET="..."
ORG="..."            # sub_org.id from the UI query
ENV="..."            # env.id from the UI query
DEPLOYMENT="..."     # deployment.id from the UI query
BROWSER_TOKEN="..."  # DevTools -> metrics:search request -> Headers -> Authorization (the part after "Bearer ")
# -----------------------

END=$(( $(date +%s) * 1000 ))
START=$(( END - 30 * 24 * 3600 * 1000 ))
URL="https://anypoint.mulesoft.com/observability/api/v1/metrics:search?offset=0&limit=1"

Q=$(cat <<EOF
SELECT LATEST("entity.id") AS entityId, LATEST("entity.name") AS name, LATEST("app.id") AS appId, LATEST("cluster.id") AS clusterId FROM "mulesoft.app.jvm.memory" WHERE "sub_org.id" = '$ORG' AND "env.id" = '$ENV' AND "deployment.id" = '$DEPLOYMENT' AND timestamp BETWEEN $START AND $END LIMIT 1
EOF
)
BODY=$(jq -n --arg q "$Q" '{query:$q}')
echo "QUERY: $Q"

APP_TOKEN=$(curl -s -X POST https://anypoint.mulesoft.com/accounts/api/v2/oauth2/token \
  -H "Content-Type: application/json" \
  -d "$(jq -n --arg id "$CLIENT_ID" --arg s "$CLIENT_SECRET" \
        '{grant_type:"client_credentials", client_id:$id, client_secret:$s}')" | jq -r .access_token)
echo "app token: ${APP_TOKEN:0:8}..."

echo "== 1. Connected app token"
curl -s -X POST "$URL" -H "Authorization: Bearer $APP_TOKEN" -H "Content-Type: application/json" -d "$BODY" | jq .

echo "== 2. Browser token"
curl -s -X POST "$URL" -H "Authorization: Bearer $BROWSER_TOKEN" -H "Content-Type: application/json" -d "$BODY" | jq .
