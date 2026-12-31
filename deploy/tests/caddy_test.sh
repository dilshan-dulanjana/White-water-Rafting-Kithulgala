#!/usr/bin/env bash
# Runs the real Caddyfile in front of a stand-in website, and checks what
# search engines are told and where guests without "www" end up.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
image=$(sed -n 's/^ *image: \(caddy:.*\)$/\1/p' docker-compose.prod.yml)
net=caddy-test-$$
cleanup() {
  docker rm -f "$net-web" "$net-caddy" >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker network create "$net" >/dev/null
docker run -d --name "$net-web" --network "$net" --network-alias web "$image" caddy respond --listen :3000 hello >/dev/null

# Plain http addresses, so that no certificate is requested.
settings=(-e ROOT_DOMAIN=http://example.test -e SITE_URL=https://www.example.test -e WEB_DOMAIN=http://www.test -e ADMIN_DOMAIN=http://admin.test -e API_DOMAIN=http://api.test -e ACME_EMAIL=ops@example.com)
mount=(-v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro")

ask() { # ask host path: the response headers and text
  curl -sSi --retry 10 --retry-delay 1 --retry-all-errors --fail -H "Host: $1" "http://$(docker port "$net-caddy" 80/tcp)$2"
}
headers() { # headers [docker options]: the website's response headers
  docker rm -f "$net-caddy" >/dev/null 2>&1 || true
  docker run -d --name "$net-caddy" --network "$net" -p 127.0.0.1::80 "${settings[@]}" "${mount[@]}" "$@" "$image" >/dev/null
  ask www.test /
}
check() { if "${@:2}"; then echo "ok    $1"; else echo "FAIL  $1"; echo "$out"; exit 1; fi; }
hidden() { grep -qi "^x-robots-tag: noindex, nofollow" <<<"$out"; }
listed() { grep -q "hello" <<<"$out" && ! grep -qi "^x-robots-tag" <<<"$out"; }
forwarded() { grep -q "^HTTP/1.1 301" <<<"$out" && grep -qix "location: $1" <<<"${out//$'\r'/}"; }
refused() { ! docker run --rm "${settings[@]}" "${mount[@]}" -e SITE_MODE="$1" "$image" caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; }

out=$(headers -e SITE_MODE=preview)
check "preview hides the website from search engines" hidden
out=$(headers -e SITE_MODE=live)
check "live lets them list it" listed
out=$(headers)
check "without the setting it is live" listed
check "a typing mistake is refused" refused prevew
out=$(ask example.test "/packages/classic-rafting?adults=2")
check "without www, guests reach the same page" forwarded "https://www.example.test/packages/classic-rafting?adults=2"
