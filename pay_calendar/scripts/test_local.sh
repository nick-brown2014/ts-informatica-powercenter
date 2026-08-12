#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE="${PAY_CALENDAR_ORACLE_IMAGE:-gvenzl/oracle-free:slim}"
CONTAINER="${PAY_CALENDAR_ORACLE_CONTAINER:-pay-calendar-oracle}"
VENV="$ROOT/pay_calendar/.venv"
export PYTHONDONTWRITEBYTECODE=1
export ORACLE_PASSWORD="${ORACLE_PASSWORD:-LocalOnlyPayCalendarPassword1}"
export DB_USER="${DB_USER:-HISTDBA}"
export DB_PASSWORD="${DB_PASSWORD:-$ORACLE_PASSWORD}"
export DB_DSN="${DB_DSN:-localhost:1521/FREEPDB1}"
cleanup() {
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker run --name "$CONTAINER" -e ORACLE_PASSWORD="$ORACLE_PASSWORD" -p 1521:1521 -d "$IMAGE" >/dev/null
for attempt in $(seq 1 90); do
  status="$(docker inspect -f '{{.State.Health.Status}}' "$CONTAINER" 2>/dev/null || true)"
  if [[ "$status" == "healthy" ]] || docker logs "$CONTAINER" 2>&1 | grep -q "DATABASE IS READY TO USE"; then break; fi
  if [[ "$attempt" == 90 ]]; then docker logs "$CONTAINER"; exit 1; fi
  sleep 5
done

python3 -m venv "$VENV"
"$VENV/bin/pip" -q install -r "$ROOT/pay_calendar/requirements.txt"
PYTHONPATH="$ROOT" "$VENV/bin/python" "$ROOT/pay_calendar/scripts/setup_oracle.py"
PYTHONPATH="$ROOT" "$VENV/bin/python" -m unittest discover -s "$ROOT/pay_calendar/tests" -v
