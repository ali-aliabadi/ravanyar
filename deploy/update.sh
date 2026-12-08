#!/bin/bash
# Deploys origin/main. CI runs it over SSH as the forced command of its deploy key,
# so that key can do nothing else on the server. Safe to run by hand too.
set -euo pipefail

# Wrapped in a function: bash reads scripts lazily, and `git reset` may rewrite this file.
main() {
  cd "$(dirname "$0")/.."
  git fetch --quiet origin main
  git reset --hard origin/main  # .env is untracked, so it survives
  cd deploy
  docker compose up -d --build --remove-orphans

  # The app checks Host and redirects plain HTTP, so ask the way nginx does.
  local host health=000 ready=000 deadline=$((SECONDS + 300))
  host=$(grep '^DJANGO_ALLOWED_HOSTS=' .env | cut -d= -f2 | cut -d, -f1)
  local -a probe=(curl --silent --max-time 5 --output /dev/null --write-out '%{http_code}'
    -H "Host: $host" -H 'X-Forwarded-Proto: https')
  while ((SECONDS < deadline)); do
    health=$("${probe[@]}" http://127.0.0.1:18082/api/health) || health=000
    ready=$("${probe[@]}" http://127.0.0.1:18082/api/ready) || ready=000
    if [[ "$health" == 200 && "$ready" == 200 ]]; then
      docker image prune -f >/dev/null || echo "image cleanup failed after readiness" >&2
      echo "deployed $(git rev-parse --short HEAD)"
      return 0
    fi
    sleep 3
  done
  echo "deployment readiness check failed (health: $health, readiness: $ready)" >&2
  docker compose logs --tail=30 app >&2
  return 1
}
main "$@"
exit
