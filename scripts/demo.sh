#!/usr/bin/env bash
# One-command local demo: build and start both services, wait until the
# inference service answers /api/v1/health, then print where to go next.
#
#   scripts/demo.sh          # same as: make demo
#   scripts/demo.sh down     # same as: make down  (stops containers, keeps the
#                            #   enrolled-template volume; add -v yourself to wipe it)
#
# Env:
#   DEMO_HEALTH_TRIES   health polls before giving up (default 90)
#   DEMO_HEALTH_SLEEP   seconds between polls        (default 2)
#   TANIK_API_URL       backend URL on the host      (default http://localhost:8000)
#   TANIK_CLIENT_URL    client URL on the host       (default http://localhost:3000)
#
# The first build downloads base images and open-iris model weights, so it
# takes minutes; later runs reuse the Docker layer cache.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_URL="${TANIK_API_URL:-http://localhost:8000}"
CLIENT_URL="${TANIK_CLIENT_URL:-http://localhost:3000}"
TRIES="${DEMO_HEALTH_TRIES:-90}"
SLEEP="${DEMO_HEALTH_SLEEP:-2}"

cd "$ROOT"

if ! command -v docker >/dev/null 2>&1; then
  echo "error: docker not found. Install Docker (with compose v2), or use the" >&2
  echo "       offline CLI instead: see apps/inference/README.md" >&2
  exit 2
fi

case "${1:-up}" in
  down)
    docker compose down
    exit 0
    ;;
  up) ;;
  *)
    echo "usage: scripts/demo.sh [up|down]" >&2
    exit 2
    ;;
esac

start=$(date +%s)
docker compose up -d --build

echo "waiting for $API_URL/api/v1/health (up to $((TRIES * SLEEP))s)..."
i=0
until curl -fsS --max-time 3 "$API_URL/api/v1/health" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge "$TRIES" ]; then
    echo "error: inference service did not become healthy after $TRIES tries." >&2
    echo "       look at: docker compose logs inference" >&2
    echo "       stop with: scripts/demo.sh down" >&2
    exit 1
  fi
  sleep "$SLEEP"
done

elapsed=$(( $(date +%s) - start ))
cat <<EOF

TANIK is up (${elapsed}s).

  Kiosk client:   $CLIENT_URL
  API health:     $API_URL/api/v1/health
  API docs:       $API_URL/docs

Try the API directly with the sample images (scripts/fetch-samples.sh first):

  curl -s -X POST $API_URL/api/v1/iris/enroll \\
    -F image=@samples/iris/subject1_a.png -F eye_side=left
  curl -s -X POST $API_URL/api/v1/iris/verify \\
    -F image=@samples/iris/subject1_b.png -F eye_side=left -F subject_id=<subject_id from enroll>

Stop it with: scripts/demo.sh down   (or: make down)
EOF
