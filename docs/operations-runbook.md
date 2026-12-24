# Competition operations

Use the `dc` function in the [deployment guide](deployment-guide.md) from the private host checkout. Keep the same Compose project, runtime file and persistent volumes. Assign an on-call lead before opening the judge window.

## Monitoring and incident response

Check the public frontend and both health routes from outside the VM every minute. Trigger investigation after two consecutive failures, an unhealthy worker, sustained 429/5xx responses, any uncertain mutation or unexpected opt-out failure. No external alert service has been activated. Check host clock sync, free disk, memory, cert renewal and backup age daily. Readiness checks the schema and clock. Worker heartbeat measures database reachability, not successful polling. Check both the desk and these aggregate queries.

```sh
dc ps -a
dc exec -T worker python -m relay.worker --health
dc logs --tail 60 api worker
dc exec -T db psql -U postgres -d relay -v ON_ERROR_STOP=1 <<'SQL'
SELECT state, last_error, count(*), min(created_at) AS oldest
FROM tms_operation GROUP BY state,last_error;
SELECT b.id, b.last_error, b.last_success, b.failures, b.blocked_until,
       count(p.id) AS calls_60s, count(p.id) FILTER (WHERE p.polling) AS polls_60s
FROM tms_budget b LEFT JOIN tms_permit p ON p.budget_id=b.id
AND p.granted > clock_timestamp()-interval '60 seconds' GROUP BY b.id;
SELECT count(*) AS overdue FROM chat WHERE reminder < clock_timestamp()-interval '1 minute';
SQL
```

Each key has a shared 30/min rolling limit, at most ten polling requests. Honor Retry-After. On throttling reduce polling, preserve interactive capacity and wait for the block to expire. Check repeated authentication failures against the correct disposable tenant without printing its key. Avoid copying raw logs, configuration, bodies, AWBs or handles into incident reports.

## Emergency pause and uncertain outcomes

1. From the host run `mv .release/control/allow-writes .release/control/paused` if the permit exists. Confirm `test ! -e .release/control/allow-writes` and check both services with `dc exec -T api test ! -e /run/control/allow-writes` and the equivalent for worker. Production checks this file inside the final dispatch transaction. Already authorized in-flight calls may finish. For a complete intake freeze also run `dc stop proxy`. Leave the worker available for read-back. Local STOP suppression remains in force. Paused remote opt-outs need priority manual follow-up.
2. New operations reaching the closed gate enter manual review with reason paused. The gate does not delete scheduled work or undo a carrier effect. Check pending authorizations before reopening. For executing or verification-required records let the lease expire and the worker reconcile. Check event time, proposal version, owner, baseline, current shipment and carrier timeline. Require a single matching effect. Never blindly reissue a POST, clear a lease, rewrite ledger history or invent a replacement idempotency key.
3. If read-back is stale, conflicting or missing, hold the shipment. Assign an ops lead. Record only the internal operation reference, timestamps and conclusion in a private incident file. Use the desk verification action where permitted. Escalate unresolved evaluator cases to the sandbox owner. Obtain fresh consent for any new correction. Keep suppression even if the opt-out write failed.
4. On a clock alarm pause ingress and dispatch. Compare UTC, NTP state and database clock. Restore clock sync before restarting processes, then inspect overdue jobs and expiration dates. Never adjust stored deadlines to force completion. A clock that is wrong on every machine before startup needs an external time reference.
5. With lead approval and stable probes restore the marker with `touch .release/control/allow-writes`, restart proxy if stopped and verify one disposable shipment. Paused review cases remain held.

## Backup, restore and rollback

Before deployment and daily, use an encrypted host volume and `umask 077`. Keep a separate encrypted, access-controlled off-host copy plus vault recovery material held separately. Confirm zero-cost capacity before using any cloud storage. Record backup time and release SHA.

```sh
backup=".release/relay-$(date -u +%Y%m%dT%H%M%SZ).dump"
dc exec -T db pg_dump -U postgres -Fc -d relay > "$backup" &&
dc exec -T db pg_restore --list < "$backup" >/dev/null
```

Test restore in a separate encrypted environment with no egress, paused writers, no proxy, the same roles and a new empty database. Run `pg_restore --exit-on-error --single-transaction --no-owner --role=relay -U postgres -d relay_restore` using the dump on stdin. Check revision 0005, operation counts, suppression, decryptability with the original vault and active leases. Compare all writes since the backup against the TMS before cutover. An old snapshot can omit successful writes. Never start two workers against divergent copies. Keep the original disk until verified. No measured recovery time guarantee.

To roll back, pause traffic, stop API and worker, retain the database and review schema compatibility. Use a clean checkout of the last reviewed SHA, its image tags and matching proxy configuration with the same private runtime directory and project name. For compatible schemas start with `dc up -d --no-build --wait` and test health, sessions, one ledger read and worker health before resuming. For incompatible schemas prefer a forward repair. Restore only after a controlled outage and independent reconciliation. Never run a destructive downgrade or remove persistent volumes during routine deployment.

## Credential lifecycle

Use new, unique desk and judge secrets. Revoke a departing operator by disabling the account and deleting its web_access sessions in a transaction. Issue a freshly provisioned account. Rotate the SSH deployment key on both ends and reverify host keys. Change DB passwords with interactive psql `\password` during downtime and update the private runtime values before recreating containers. Renew database TLS before expiry, replacing the certificate and key together. Changing the vault root without re-encrypting existing data loses access. Preserve it for recovery and use a fresh isolated instance and new vault for a new competition. Escalate a suspected compromise and freeze immediately.

Retain encrypted evaluator credentials only through judging and necessary reconciliation. At close block public ingress, drain and verify all outstanding operations, then stop API and worker. Review open chats, manual holds and delayed jobs. With lead sign-off, revoke sandbox keys through the issuer where available, remove browser capabilities and delete eval_secret rows in the isolated competition database. Disable ENABLE_EVAL and DESK_ENABLED, retire the desk key and remove the dispatch permit. Verify zero remaining credentials. Retire the dedicated volume, cert and vault once records are no longer needed. Delete encrypted competition backups within seven days of closure unless an unresolved incident requires documented retention. These are operator procedures, not automatic TTLs.
