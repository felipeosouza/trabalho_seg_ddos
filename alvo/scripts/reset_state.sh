#!/bin/sh
set -eu

# Descarta estado de conexões entre cenários para reduzir interferência entre testes.
echo "[reset_state] Limpando tabela de conexões (conntrack)..."
conntrack -F 2>/dev/null || true

# Recarrega o servidor para começar cada medição com a configuração atual.
echo "[reset_state] Recarregando Nginx..."
nginx -t
nginx -s reload
sleep 2