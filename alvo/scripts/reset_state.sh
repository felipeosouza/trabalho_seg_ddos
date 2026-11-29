#!/bin/sh
set -eu

echo "[reset_state] Limpando tabela de conexões (conntrack)..."
conntrack -F 2>/dev/null || true

echo "[reset_state] Recarregando Nginx..."
nginx -t
nginx -s reload
sleep 2