#!/usr/bin/env bash
# Usage: deploy/deploy.sh <vps|cloudflare> <staging|production> [--dry-run]
#        deploy/deploy.sh vps rollback <staging|production> [--dry-run]
# A VPS deploy also sends backend/data/app.db, so run `make refresh` and `make scores` first.
# A rollback starts the last different image and keeps the newest data.
# Production needs FACTORY_APPROVED_PRODUCTION=<app name> set by the owner in their own shell, plus a typed confirmation.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

stop() { echo "$1" >&2; exit 1; }
dry=0; asked=""
for arg in "$@"; do
  if [ "$arg" = --dry-run ]; then dry=1; else asked="$asked $arg"; fi
done
allowed='^ (vps|cloudflare)( rollback)? (staging|production)$'
[[ "$asked" =~ $allowed ]] || stop "Usage: deploy/deploy.sh <vps|cloudflare> [rollback] <staging|production> [--dry-run]"
target="${BASH_REMATCH[1]}"; rollback="${BASH_REMATCH[2]}"; env="${BASH_REMATCH[3]}"
app="${APP_NAME:-app}"
name="$(echo "$app" | tr '[:upper:]' '[:lower:]')"  # Docker and Cloudflare refuse capitals
run() { echo "+ $*"; [ "$dry" = 1 ] || "$@"; }

if [ "$env" = production ] && [ "$dry" = 0 ]; then
  [ "${FACTORY_APPROVED_PRODUCTION:-}" = "$app" ] || { echo "Production release needs the owner's approval: export FACTORY_APPROVED_PRODUCTION=$app in your own shell." >&2; exit 1; }
  read -r -p "Type '$app' to release to production: " answer
  [ "$answer" = "$app" ] || { echo "Aborted." >&2; exit 1; }
fi

case "$target" in
  vps)
    : "${VPS_HOST:?set VPS_HOST in .env}"; dir="${VPS_DIR:-/opt/apps}/$app-$env"
    port="$([ "$env" = production ] && echo "${PROD_PORT:-8100}" || echo "${STAGING_PORT:-8101}")"
    # The website runs as the owner of its data, and never as root.
    start="{ [ \$(id -u) != 0 ] || chown -R 1000:1000 data; } && OWNER=\$(ls -nd data | awk '{print \$3\":\"\$4}') APP=$app-$env PORT=$port docker compose up -d"
    if [ -n "$rollback" ]; then
      run ssh "$VPS_HOST" "cd $dir && prev=\$(cat PREVIOUS_IMAGE) && cur=\$(cat CURRENT_IMAGE) && echo \$prev > CURRENT_IMAGE && echo \$cur > PREVIOUS_IMAGE && export IMAGE=\$prev && $start"
      exit 0
    fi
    db=backend/data/app.db
    [ "$(sqlite3 -readonly "$db" "SELECT count(*) > 0 FROM results" 2>/dev/null)" = 1 ] || stop "$db has no results to deploy. Run make refresh first."
    now="$(date +%Y%m%d%H%M%S)"
    tag="$name:$(git rev-parse --short HEAD 2>/dev/null || echo "$now")"
    # The build includes uncommitted changes, so it can't share an image name with the commit.
    [ -z "$(git status --porcelain 2>/dev/null)" ] || tag="$tag-$now"
    run docker build --platform linux/amd64 -t "$tag" .
    copy="$(mktemp -d)"; trap 'rm -rf "$copy"' EXIT
    run sqlite3 -readonly "$db" ".backup '$copy/app.db'"  # safe even during a refresh
    run ssh "$VPS_HOST" "mkdir -p $dir/data"
    if [ "$dry" = 1 ]; then echo "+ docker save $tag | ssh $VPS_HOST docker load"; else docker save "$tag" | ssh "$VPS_HOST" docker load; fi
    run scp deploy/docker-compose.yml "$VPS_HOST:$dir/docker-compose.yml"
    run scp "$copy/app.db" "$VPS_HOST:$dir/data/app.db.new"
    # Deploying the same image again must not make it its own rollback.
    run ssh "$VPS_HOST" "cd $dir && { [ ! -f CURRENT_IMAGE ] || grep -qxF $tag CURRENT_IMAGE || cp CURRENT_IMAGE PREVIOUS_IMAGE; } && echo $tag > CURRENT_IMAGE && mv data/app.db.new data/app.db && export IMAGE=$tag && $start"
    echo "Health check: curl -fsS http://127.0.0.1:$port/api/health (on the VPS, behind your reverse proxy)" ;;
  cloudflare)
    [ -z "$rollback" ] || stop "Rollback on Cloudflare: 'wrangler rollback' (Workers versions)."
    : "${API_ORIGIN:?set API_ORIGIN in .env (where the API container runs)}"
    run npm --prefix frontend run build
    run npx wrangler@4 deploy -c deploy/wrangler.jsonc --name "$name$([ "$env" = production ] || echo "-staging")" --var "API_ORIGIN:$API_ORIGIN" ;;
esac
