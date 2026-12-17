#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f .env ]]; then
  cp .env.example .env
fi

start_ns="$(python3 -c 'import time; print(time.monotonic_ns())')"
DATA_MODE=demo PERSISTENCE_AUTO_INIT=false docker compose -p nieve-demo up -d --build

ready=0
for _ in $(seq 1 60); do
  if curl --fail --silent http://127.0.0.1:8000/ready >/dev/null; then
    ready=1
    break
  fi
  sleep 5
done

if [[ "$ready" -ne 1 ]]; then
  echo "Demo failed readiness. Recent API logs:" >&2
  docker compose -p nieve-demo logs --tail=100 api >&2 || true
  exit 1
fi

end_ns="$(python3 -c 'import time; print(time.monotonic_ns())')"
elapsed_ms="$(((end_ns - start_ns) / 1000000))"
echo "clean_clone_demo_ready=true"
echo "clean_clone_demo_elapsed_ms=$elapsed_ms"
echo "Open http://localhost:8000"
echo "The demo uses synthetic weather data and a local PostGIS database."
