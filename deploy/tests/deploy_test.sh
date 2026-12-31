#!/usr/bin/env bash
# Tests deploy.sh with a stand-in "docker" that only writes down what it was asked. Needs no Docker.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
cp "$(dirname "$(readlink -f "$0")")/../deploy.sh" "$work/"
echo "GHCR_OWNER=someone" >"$work/.env"
mkdir "$work/bin"
cat >"$work/bin/docker" <<'STUB'
#!/usr/bin/env bash
echo "$*" >>"$LOG"
# Commit bbb... never becomes healthy; commit ccc... cannot be downloaded.
case "$*" in
  *" up "*api* | *" up "*web*) ! grep -q "=b\{40\}" releases.env ;;
  *" pull "*) ! grep -q "=c\{40\}" releases.env ;;
  "image ls"*) for n in 1 2 3 4 5 6 7; do echo "ghcr.io/someone/kithulgala-web:$n"; done ;;
esac
STUB
chmod +x "$work/bin/docker"
export PATH="$work/bin:$PATH" LOG="$work/log"
sha() { printf "$1%.0s" {1..40}; }
run() { : >"$LOG"; SSH_ORIGINAL_COMMAND="$1" bash "$work/deploy.sh" >"$work/out" 2>&1; }
check() { if "${@:2}"; then echo "ok    $1"; else echo "FAIL  $1"; cat "$work/out" "$LOG"; exit 1; fi; }
fails() { ! "$@"; }
has() { grep -q -- "$1" "$2"; }

check "a good release succeeds" run "web $(sha a)"
check "and is remembered" has "^WEB_TAG=$(sha a)$" "$work/releases.env"
check "only this service's sixth and older images go" has "^image rm ghcr.io/someone/kithulgala-web:6 ghcr.io/someone/kithulgala-web:7$" "$LOG"
check "another service keeps its own version" run "api $(sha d)"
check "the first one is untouched" has "^WEB_TAG=$(sha a)$" "$work/releases.env"
check "the API settles its database before switching" has "run --rm --no-deps -T api python -m app.scripts.seed" "$LOG"
check "an unhealthy release fails" fails run "web $(sha b)"
check "and the previous version is back" has "^WEB_TAG=$(sha a)$" "$work/releases.env"
check "and running" has "Rolled back to $(sha a)" "$work/out"
check "a missing image fails" fails run "web $(sha c)"
check "and changes nothing" has "^WEB_TAG=$(sha a)$" "$work/releases.env"
for bad in "" "web" "web main" "db $(sha a)" "web $(sha a)0" "web \$(id)" "bash -i"; do
  check "refuses '${bad:0:20}'" fails run "$bad"
  check "without calling docker" test ! -s "$LOG"
done
