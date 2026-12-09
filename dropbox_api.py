CLIENT_ID="..."
CLIENT_SECRET="..."
ORG="..."        # sub_org.id from the UI query
ENV="..."        # env.id from the UI query
ENTITY="..."     # entity.id of one app, from the UI query

END=$(( $(date +%s) * 1000 ))
START_1H=$(( END - 3600 * 1000 ))
START_30D=$(( END - 30 * 24 * 3600 * 1000 ))

TOKEN=$(curl -s -X POST https://anypoint.mulesoft.com/accounts/api/v2/oauth2/token \
  -H "Content-Type: application/json" \
  -d "$(jq -n --arg id "$CLIENT_ID" --arg s "$CLIENT_SECRET" \
        '{grant_type:"client_credentials", client_id:$id, client_secret:$s}')" | jq -r .access_token)
echo "token: ${TOKEN:0:8}..."

run() {
  curl -s -X POST https://anypoint.mulesoft.com/observability/api/v1/metrics:search \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "$(jq -n --arg q "$1" '{query:$q}')" | jq .
}

echo "== A: one app, last 1h (same as UI)"
run "SELECT timestamp, COUNT(requests) AS requestVolume FROM \"mulesoft.entity\" WHERE \"sub_org.id\" = '$ORG' AND \"env.id\" = '$ENV' AND \"entity.id\" = '$ENTITY' AND timestamp BETWEEN $START_1H AND $END ORDER BY timestamp ASC TIMESERIES PT1M LIMIT 60"

echo "== B: all apps, last 1h, no entity filter"
run "SELECT \"entity.id\", COUNT(requests) AS requests FROM \"mulesoft.entity\" WHERE \"sub_org.id\" = '$ORG' AND \"env.id\" = '$ENV' AND timestamp BETWEEN $START_1H AND $END GROUP BY \"entity.id\" LIMIT 100"

echo "== C: app list from metrics, last 30d"
run "SELECT \"entity.id\", LATEST(\"entity.name\") AS name FROM \"mulesoft.app.jvm.memory\" WHERE \"sub_org.id\" = '$ORG' AND \"env.id\" = '$ENV' AND timestamp BETWEEN $START_30D AND $END GROUP BY \"entity.id\" LIMIT 100"
