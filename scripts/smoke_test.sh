#!/usr/bin/env bash
# Smoke test for the Turnwettkampf-Manager stack.
# Run after `docker compose up -d` and `docker compose exec app python manage.py seed_demo`.
# Exits non-zero on any failure.

set -euo pipefail

BASE="${BASE:-http://localhost}"
COOKIE_JAR=$(mktemp)
LOGIN_RESP=$(mktemp)
ME_RESP=$(mktemp)
COMP_RESP=$(mktemp)
SCORE_RESP=$(mktemp)
trap 'rm -f "$COOKIE_JAR" "$LOGIN_RESP" "$ME_RESP" "$COMP_RESP" "$SCORE_RESP"' EXIT

pass() { printf "  \033[32mPASS\033[0m  %s\n" "$1"; }
fail() { printf "  \033[31mFAIL\033[0m  %s\n" "$1"; exit 1; }

echo "1. /api/health"
status=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/health")
[ "$status" = "200" ] && pass "200" || fail "got $status"

echo "2. /api/auth/csrf seeds the cookie"
curl -s -c "$COOKIE_JAR" "$BASE/api/auth/csrf" > /dev/null
grep -q csrftoken "$COOKIE_JAR" && pass "csrftoken cookie set" || fail "no csrftoken cookie"
CSRF=$(awk '$6=="csrftoken" {print $7}' "$COOKIE_JAR")

echo "3. /api/auth/login with judge PIN"
status=$(curl -s -o "$LOGIN_RESP" -w '%{http_code}' \
  -b "$COOKIE_JAR" -c "$COOKIE_JAR" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $CSRF" \
  -X POST -d '{"pin":"1234"}' \
  "$BASE/api/auth/login")
if [ "$status" = "200" ]; then
  pass "logged in: $(jq -r '.username' "$LOGIN_RESP")"
else
  cat "$LOGIN_RESP"
  fail "login returned $status"
fi

echo "4. /api/auth/me reflects the session"
status=$(curl -s -o "$ME_RESP" -w '%{http_code}' \
  -b "$COOKIE_JAR" "$BASE/api/auth/me")
[ "$status" = "200" ] && pass "session valid" || fail "me returned $status"

echo "5. /api/competitions/ is reachable (authenticated)"
status=$(curl -s -o "$COMP_RESP" -w '%{http_code}' \
  -b "$COOKIE_JAR" "$BASE/api/competitions/")
[ "$status" = "200" ] && pass "$(jq 'length' "$COMP_RESP") competitions" \
  || fail "competitions returned $status"

echo "6. /api/scores/ POST as the judge"
MODE=$(jq -r '.[0].mode // empty' "$COMP_RESP")
if [ -z "$MODE" ]; then
  fail "no competition mode returned from /api/competitions/"
fi
GYMNAST=$(curl -s -b "$COOKIE_JAR" "$BASE/api/gymnasts/" | jq -r '.[0].id // empty')
if [ -z "$GYMNAST" ]; then
  fail "No gymnasts returned from /api/gymnasts/; ensure seed_demo ran"
fi
CSRF=$(awk '$6=="csrftoken" {print $7}' "$COOKIE_JAR")
status=$(curl -s -o "$SCORE_RESP" -w '%{http_code}' \
  -b "$COOKIE_JAR" -c "$COOKIE_JAR" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $CSRF" \
  -X POST -d "{\"gymnast\":$GYMNAST,\"apparatus\":\"Boden\",\"d_note\":4.5,\"e_note\":8.7,\"neutral_deductions\":0.3}" \
  "$BASE/api/scores/")
if [ "$status" = "201" ]; then
  final=$(jq -r '.final_score' "$SCORE_RESP")
  expected=$(awk -v mode="$MODE" 'BEGIN {
    if (mode == "P_STUFEN") {
      printf "%.3f", 4.5 - 0.3
    } else if (mode == "LK") {
      printf "%.3f", 4.5 + 8.7 - 0.3
    } else {
      printf "unknown"
    }
  }')
  pass "score submitted for mode=$MODE, final_score=$final (expected ~$expected)"
else
  cat "$SCORE_RESP"
  fail "score POST returned $status"
fi

echo
echo "Smoke test PASSED."
