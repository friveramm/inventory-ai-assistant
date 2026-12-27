#!/usr/bin/env bash
# Gestiona un clúster de PostgreSQL propio del proyecto, sin sudo.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
bin="${PG_BIN:-/usr/lib/postgresql/18/bin}"
data="$root/.pgdata"
run="$root/.pgrun"
port="${PGPORT_LOCAL:-54329}"

case "${1:-}" in
  init)
    [[ -e "$data/PG_VERSION" ]] && { echo "El clúster ya existe."; exit 0; }
    umask 077
    pwfile="$(mktemp)"
    trap 'rm -f "$pwfile"' EXIT
    python3 -c 'import secrets; print(secrets.token_urlsafe(18))' > "$pwfile"
    "$bin/initdb" -D "$data" -U inventory --encoding=UTF8 --locale=C.UTF-8 \
      --auth-local=trust --auth-host=scram-sha-256 --pwfile="$pwfile" >/dev/null
    cp "$pwfile" "$data/password"
    cat >> "$data/postgresql.conf" <<CONF
listen_addresses = '127.0.0.1'
port = $port
unix_socket_directories = '$run'
unix_socket_permissions = 0700
max_wal_size = '256MB'
CONF
    echo "Clúster creado. Clave para DBeaver en .pgdata/password"
    ;;
  start)
    mkdir -p -m 700 "$run"
    "$bin/pg_ctl" -D "$data" -l "$data/server.log" -w start
    "$bin/psql" -h "$run" -p "$port" -U inventory -d postgres -tAc \
      "SELECT 1 FROM pg_database WHERE datname = 'inventory'" | grep -q 1 ||
      "$bin/createdb" -h "$run" -p "$port" -U inventory inventory
    ;;
  stop) "$bin/pg_ctl" -D "$data" -w stop ;;
  status) "$bin/pg_ctl" -D "$data" status ;;
  *) echo "Uso: $0 {init|start|stop|status}" >&2; exit 2 ;;
esac
