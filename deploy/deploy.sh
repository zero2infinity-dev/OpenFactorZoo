#!/usr/bin/env bash
# Usage: deploy/deploy.sh <vps|cloudflare> <staging|production> [--dry-run]
#        deploy/deploy.sh <vps|cloudflare> rollback <staging|production>   (vps only)
# Production needs FACTORY_APPROVED_PRODUCTION=<app name> set by the owner in their own shell, plus a typed confirmation.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

target="${1:?target: vps|cloudflare}"; env="${2:?env: staging|production|rollback}"; shift 2 || true
rollback_env=""; [ "$env" = rollback ] && { rollback_env="${1:?rollback needs staging|production}"; shift; }
dry=0; [ "${1:-}" = "--dry-run" ] && dry=1
real_env="${rollback_env:-$env}"
app="${APP_NAME:-app}"
run() { echo "+ $*"; [ "$dry" = 1 ] || "$@"; }

if [ "$real_env" = production ] && [ "$dry" = 0 ]; then
  [ "${FACTORY_APPROVED_PRODUCTION:-}" = "$app" ] || { echo "Production release needs the owner's approval: export FACTORY_APPROVED_PRODUCTION=$app in your own shell." >&2; exit 1; }
  read -r -p "Type '$app' to release to production: " answer
  [ "$answer" = "$app" ] || { echo "Aborted." >&2; exit 1; }
fi

case "$target" in
  vps)
    : "${VPS_HOST:?set VPS_HOST in .env}"; dir="${VPS_DIR:-/opt/apps}/$app-$real_env"
    port="$([ "$real_env" = production ] && echo "${PROD_PORT:-8100}" || echo "${STAGING_PORT:-8101}")"
    if [ -n "$rollback_env" ]; then
      run ssh "$VPS_HOST" "cd $dir && prev=\$(cat PREVIOUS_IMAGE) && cur=\$(cat CURRENT_IMAGE) && echo \$prev > CURRENT_IMAGE && echo \$cur > PREVIOUS_IMAGE && IMAGE=\$prev APP=$app-$real_env PORT=$port docker compose up -d"
      exit 0
    fi
    tag="$app:$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)"
    run docker build --platform linux/amd64 -t "$tag" .
    run ssh "$VPS_HOST" "mkdir -p $dir"
    if [ "$dry" = 1 ]; then echo "+ docker save $tag | ssh $VPS_HOST docker load"; else docker save "$tag" | ssh "$VPS_HOST" docker load; fi
    run scp deploy/docker-compose.yml "$VPS_HOST:$dir/docker-compose.yml"
    run ssh "$VPS_HOST" "cd $dir && { [ -f CURRENT_IMAGE ] && cp CURRENT_IMAGE PREVIOUS_IMAGE || true; } && echo $tag > CURRENT_IMAGE && IMAGE=$tag APP=$app-$real_env PORT=$port docker compose up -d"
    echo "Health check: curl -fsS http://127.0.0.1:$port/api/health (on the VPS, behind your reverse proxy)" ;;
  cloudflare)
    [ -n "$rollback_env" ] && { echo "Rollback on Cloudflare: 'wrangler rollback' (Workers versions)." >&2; exit 1; }
    : "${API_ORIGIN:?set API_ORIGIN in .env (where the API container runs)}"
    run npm --prefix frontend run build
    name="$app$([ "$real_env" = production ] || echo "-staging")"
    run npx wrangler@4 deploy -c deploy/wrangler.jsonc --name "$name" --var "API_ORIGIN:$API_ORIGIN" ;;
  *) echo "unknown target $target" >&2; exit 1 ;;
esac
