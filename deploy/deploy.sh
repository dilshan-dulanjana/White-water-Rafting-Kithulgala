#!/usr/bin/env bash
# Switches one service to the image of one commit, and back again if it does not become healthy.
#   ./deploy.sh api|web|admin <40-character commit SHA>
# GitHub's SSH key is limited to this script (see bootstrap-vps.sh), so its request
# arrives in SSH_ORIGINAL_COMMAND. Both parts are checked strictly before use.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

read -r service sha _ <<<"${SSH_ORIGINAL_COMMAND:-$*}" || true
case "${service:-}" in
  api) key=API_TAG containers=(api worker beat) ;;
  web) key=WEB_TAG containers=(web) ;;
  admin) key=ADMIN_TAG containers=(admin) ;;
  *) echo "Usage: deploy.sh api|web|admin <commit SHA>" >&2; exit 2 ;;
esac
[[ "${sha:-}" =~ ^[0-9a-f]{40}$ ]] || { echo "Not a full commit SHA" >&2; exit 2; }

# The three repositories may release at the same moment: one at a time.
exec 9>.deploy.lock
flock -w 600 9 || { echo "Another release is still running" >&2; exit 1; }

touch releases.env
previous=$(sed -n "s/^$key=//p" releases.env)

compose() { docker compose --env-file .env --env-file releases.env "$@"; }
use() {
  { grep -v "^$key=" releases.env || true; echo "$key=$1"; } >releases.env.new
  mv releases.env.new releases.env
}
start() { compose up -d --no-deps --wait --wait-timeout 150 "${containers[@]}"; }
release() {
  compose pull --quiet "${containers[@]}" || return 1
  if [ "$service" = api ]; then
    # A dry run as well: it reads the settings and connects to the database before anything is replaced.
    compose up -d --wait redis && compose run --rm --no-deps -T api python -m app.scripts.seed || return 1
  fi
  start
}
# Keeps this service's five newest images for rolling back, and touches no other project's images.
remove_old_images() {
  local image
  image=ghcr.io/$(sed -n 's/^GHCR_OWNER=//p' .env)/kithulgala-$service
  docker image ls "$image" --format '{{.Repository}}:{{.Tag}}' | tail -n +6 | xargs -r docker image rm >/dev/null
}

echo "Releasing $service $sha (now: ${previous:-nothing})"
use "$sha"
if release; then
  echo "Released $service $sha"
  remove_old_images || true
  exit 0
fi

echo "$service $sha did not become healthy" >&2
compose logs --tail 40 "${containers[@]}" >&2 || true
if [ -n "$previous" ]; then
  use "$previous"
  start && echo "Rolled back to $previous" >&2
fi
exit 1
