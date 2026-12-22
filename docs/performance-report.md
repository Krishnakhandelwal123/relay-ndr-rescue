# Local performance and failure review

## Workload and measurements

Run [load_check.py](../evaluation/load_check.py) with RELAY_NDR_FILE pointing to the private pack, the test environment from [evaluation setup](../evaluation/README.md) and an empty migrated PostgreSQL database. The script calls Intake.store with pages of 50. It uses a local ASGI app and simulated HTTPX transport. Timings use a monotonic clock, with nearest-rank percentiles rounded to 0.1 ms. These are single-run measurements on the development machine with other validation running. The hosted service received no load test.

| Stage | Observations | Elapsed | Throughput |
|---|---:|---:|---:|
| Pilot import | 2,000 events | 11.19 s | 178.8 rows/s |
| Complete replay | 2,000 events | 7.40 s | 270.3 rows/s |
| Mixed queue, chat and reminder workload | 40 queue calls, 12 customer turns, two silent cases | 8.05 s | 4.97 queue reads/s during the mixed window |

Both imports ended with 2,000 pilot events in addition to the 20 synthetic seeds. The mixed run returned 40/40 successful paged reads with four readers alternating between unfiltered and address-only scopes. The four synthetic chats each scheduled once despite a repeated confirmation. The two silent cases produced one reminder each, two escalations and zero shipment writes. These cases use independent test tenants. No duplicates were observed. The peak sampled pool occupancy was ten checked-out connections.

| Sample | n | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|---:|
| Import SQL | 723 | 13.8 | 45.1 | 71.7 |
| Mixed SQL | 1,120 | 22.1 | 128.9 | 336.0 |
| Queue request | 40 | 706.0 | 1,247.7 | 1,308.9 |
| Customer turn | 12 | 734.0 | 4,313.0 | 4,313.0 |

Timing includes local resource contention. Twelve turns are too few to estimate a reliable tail. SQL timings cover cursor execution, excluding result transformation and pool wait. The fixture intentionally leaves imported cases unopened. The measured backlog was 2,012 unopened shipments including synthetic seeds, of which 2,010 were already overdue by attempt time. This does not measure a real outreach SLA.

## Quota and failure interpretation

[Transport tests](../backend/tests/integration/test_transport.py) use a shared database budget across spawned processes. The admission check granted ten background permits and twenty interactive permits, rejecting further reservations in that window. This observed maximum of 30 permits per key per minute measures admission, not HTTP throughput. Pagination tests advance permit ages to exercise 40 pages. The load script bypasses remote page requests and cannot establish time to import over a rate-limited network. Polling reserves capacity for interaction. A 40-page initial backlog may therefore span several quota windows. No live 429 was induced.

The queue repeats a count and a data query with a latest-operation lookup. Conversation writes lock tenant state. Both are candidates for measurement under sustained single-tenant load. Profile query plans before adding indexes or changing serialization. The current run does not justify increasing the connection pool, relaxing tenant checks or bypassing quotas. The standalone API and worker health smoke test, concurrent polling claim test, virtual reminder clock and spawned quota test cover separate boundaries. A sustained multi-process mixed soak with real worker scheduling and an actual process kill remains outstanding.
