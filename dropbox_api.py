Q='<paste the exact AMQL line from your log>'

# 1. connected app token (what the script uses)
curl -s -X POST https://anypoint.mulesoft.com/observability/api/v1/metrics:search \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d "$(jq -n --arg q "$Q" '{query:$q}')" | jq .

# 2. browser token (DevTools -> metrics:search request -> Headers -> Authorization)
curl -s -X POST https://anypoint.mulesoft.com/observability/api/v1/metrics:search \
  -H "Authorization: Bearer <browser token>" -H "Content-Type: application/json" \
  -d "$(jq -n --arg q "$Q" '{query:$q}')" | jq .
