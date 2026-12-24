# Deploying the competition candidate

Use a personal sandbox only. Publication and hosting are separate decisions. Approval covers only zero-cost personal OCI resources once a personal tenancy and hostname are available. No AWS, company infrastructure, upgrades, purchases or trial-only capacity.

## Hosting decision

| Option | Worker and latency | PostgreSQL and lifetime | HTTPS and limits |
|---|---|---|---|
| [OCI Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) | One A1 VM keeps both processes resident. No service sleep timer. Arm build and sandbox round-trip still need validation. | Self-managed PostgreSQL on persistent disk. Account-lifetime allowance, subject to capacity and idle reclamation over seven days. | Caddy with approved DNS. Current home-region allowance up to 2 OCPUs, 12 GB and 200 GB block storage in aggregate. Confirm remaining entitlement first. |
| [Render Free](https://render.com/docs/free) | Web service sleeps after 15 idle minutes, wake around one minute. No included dedicated background worker. | Managed free database expires after 30 days. Web filesystem ephemeral. | Managed TLS. 750 free instance hours per workspace per month. |
| [Railway Free](https://docs.railway.com/pricing/free-trial) | Three services, 0.5 GB each, serverless idle sleep. Polling can exhaust the shared monthly allowance. | Volume data persists across sleep. Trial volume deletion rules and exhausted credits make continuity uncertain. | Managed domains and TLS. $5 monthly usage cap on Free, separate initial 30-day trial. |
| [Lightsail](https://aws.amazon.com/lightsail/pricing/) | Resident Docker services possible. | Persistent VM disk, self-managed DB. | Standard VM bundle incurs recurring charges. Outside authorization. |

Prefer OCI A1 with 2 OCPUs, 6 GB RAM and a 50 GB boot volume if all applicable compute, IP, network, storage and backup estimates are zero and capacity exists. Check Always Free eligibility in the personal home region. Stop on any charge or plan upgrade. Free compute offers no availability guarantee. Keep an independent encrypted backup and check capacity through judging. No public latency measurement exists.

## First deployment

1. Require a supported ARM64 Linux image, patched Docker Engine with Compose v2, Git, OpenSSL, curl, synchronized UTC clock and sufficient space. Restrict SSH to the administrator. Expose TCP 80 and 443 only for web traffic in both cloud and host firewalls. Point an approved DNS name to this host and remove stale AAAA records. [Caddy](https://caddyserver.com/docs/automatic-https) needs reachable DNS and ports for public certificates.
2. Clone the public repository into a dedicated `/srv/relay` checkout and check out the exact reviewed main commit with successful CI. Verify the base images support ARM64 before launch. Use the same project name and disk for every update. For a new install only, set `HOST` to the approved DNS name and run the following from the checkout.

```sh
umask 077
test -n "$HOST"
sh infra/bootstrap.sh "$HOST"
export RELEASE_ID=$(git rev-parse HEAD)
dc() { docker compose --env-file .release/runtime.env -f compose.release.yaml "$@"; }
dc config --quiet
dc build api frontend
dc up -d --wait db
dc run --rm --no-deps migrate
dc run --rm --no-deps migrate alembic -c backend/alembic.ini check
```

3. Bootstrap refuses an existing directory. It generates a fresh database administrator password, separate application login, tenant UUID, vault root and one-year database TLS keypair. Protect the host directory and back up the vault separately before traffic. Never copy development dotenv files, databases, passwords or local test volumes. Use a private editor or secret manager to add a fresh **dedicated synthetic** desk key as `TMS_API_KEY` to the mode-600 runtime file. Never reuse an evaluator key. Run `dc run --rm --no-deps api python -m relay.provision judge Reviewer --lead` interactively with a unique password-manager passphrase of at least 24 random characters. Restrict accounts by brand when possible. No account exists by default.
4. Only with that active disposable tenant set `DESK_ENABLED=true` to enable polling and in-app openings. For evaluator-only deployment omit the desk key and leave polling disabled. The evaluation scheduler runs independently. The release uses `ENABLE_EVAL=true` and deterministic interpretation. Browser credentials never enter the frontend image. Store no secrets in commands, URLs, Actions logs or tickets. Treat Docker access as privileged.
5. With ingress restricted for preflight, start the stack. Migrations run to completion under a transaction advisory lock before either application process starts. The repeated upgrade at head is safe. There are at most ten pooled connections per application process. SQL errors suppress statement details. Only Caddy publishes ports. Verify DNS, certificate chain, operator access and both container probes. Then permit sandbox dispatch and open judging traffic.

```sh
dc up -d --no-build --wait --wait-timeout 240
dc ps
dc exec -T worker python -m relay.worker --health
curl -fsS "https://$HOST/health/ready"
touch .release/control/allow-writes
```

6. Run the [smoke checklist](deployment-validation.md). Share the verified origin and judge username privately, conveying the password through a separate approved secure channel. Judges use `/ops`. A lead issues a single-use customer invitation to `/chat`. Automated callers use the two [README contracts](../README.md) directly with their own sandbox credentials. Never publish session cookies, invitation URLs or conversation handles.

## Release automation

[CI](../.github/workflows/ci.yml) runs on pushes and PRs without deployment credentials. Check all three jobs for the exact SHA. Standard public Linux runners only. [Deployment](../.github/workflows/deploy.yml) is manual, main-only, serialized and gated on the successful push check. Before enabling it, protect the competition environment with reviewer approval and a main-only policy. Install a root-owned copy of [deploy.sh](../infra/deploy.sh) outside the checkout, executable, as the only permitted command on a dedicated deployment key using `restrict,command="/usr/local/sbin/relay-deploy"` in authorized_keys. Restrict outbound SSH to the trusted host with pinned host keys. Do not broaden SSH access for hosted runners. Use an approved runner with authorized network access or deploy manually. Set environment secrets RELEASE_TARGET (user@host), RELEASE_KNOWN_HOSTS (independently verified) and RELEASE_SSH_KEY. Never put application secrets in this workflow.

Keep the host checkout on a clean main branch. Take a backup, drain requests, then dispatch from main. The host takes an exclusive lock, validates the SHA against origin, builds before downtime, stops writers, runs gated upgrades and checks readiness. Recheck externally after every change. First deployment and recovery require the [operator runbook](operations-runbook.md).
