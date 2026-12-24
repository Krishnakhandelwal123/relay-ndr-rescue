#!/bin/sh
# Run once from the checkout root. Never overwrite an existing vault.
set -eu
umask 077
host=${1:?supply the approved DNS hostname}
case "$host" in *[!a-zA-Z0-9.-]*|.*|-*) exit 2 ;; esac
mkdir .release
mkdir .release/control
chmod 755 .release/control
openssl req -x509 -newkey rsa:3072 -nodes -days 365 -subj /CN=db \
    -addext subjectAltName=DNS:db -keyout .release/db.key -out .release/db.crt
chmod 644 .release/db.crt
{
    printf 'RELAY_HOST=%s\n' "$host"
    printf 'TMS_TENANT_ID=%s\n' "$(cat /proc/sys/kernel/random/uuid)"
    for field in ADMIN_DB_PASS RELAY_DB_PASS TMS_VAULT_HEX; do
        value=$(openssl rand -hex 32)
        printf '%s=%s\n' "$field" "$value"
    done
} > .release/runtime.env
# Dispatch remains paused until an operator creates control/allow-writes.
