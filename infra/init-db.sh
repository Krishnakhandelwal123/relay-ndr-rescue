#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -d relay <<'SQL'
\getenv secret RELAY_DB_PASS
CREATE ROLE relay LOGIN PASSWORD :'secret';
ALTER DATABASE relay OWNER TO relay;
REVOKE CONNECT ON DATABASE relay FROM PUBLIC;
GRANT CONNECT ON DATABASE relay TO relay;
SQL
