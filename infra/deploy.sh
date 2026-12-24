#!/bin/sh
# Install outside the checkout as a forced SSH command. No arbitrary shell.
set -eu
cd /srv/relay
exec 9>.release/deploy.lock
flock -n 9
revision=${SSH_ORIGINAL_COMMAND:-}
case "$revision" in *[!a-f0-9]*) exit 2 ;; esac
test "${#revision}" = 40
test -z "$(git status --porcelain)"
git fetch --no-tags origin main
test "$(git rev-parse FETCH_HEAD)" = "$revision"
git merge --ff-only FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"
export RELEASE_ID="$revision"
dc() { docker compose --env-file .release/runtime.env -f compose.release.yaml "$@"; }
dc config --quiet
dc build api frontend
dc stop proxy frontend api worker
dc up -d --no-build --wait --wait-timeout 240
dc exec -T worker python -m relay.worker --health
dc exec -T proxy sh -ec 'wget -q -O /dev/null "https://$RELAY_HOST/health/ready"'
