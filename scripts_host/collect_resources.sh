#!/bin/bash
set -eu

# Coleta recursos do container alvo no host enquanto o monitor coleta HTTP.
DURACAO="${1:?Uso: collect_resources.sh <duracao> <arquivo_saida>}"
SAIDA="${2:?Uso: collect_resources.sh <duracao> <arquivo_saida>}"
ALVO="alvo"

echo "timestamp,cpu_pct,mem_mb,syn_recv,established" > "$SAIDA"

INICIO=$(date +%s)
FIM=$((INICIO + DURACAO))

echo "[collect_resources] alvo=${ALVO} duracao=${DURACAO}s saida=${SAIDA}"

while [ "$(date +%s)" -lt "$FIM" ]; do
    TS=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)

    # docker stats fornece métricas do container sem iniciar um processo persistente.
    STATS=$(docker stats --no-stream --format "{{.CPUPerc}} {{.MemUsage}}" "$ALVO")
    CPU=$(echo "$STATS" | awk '{print $1}' | tr -d '%')
    MEM=$(echo "$STATS" | awk '{print $2}' | sed 's/MiB//g' | sed 's/MB//g' | sed 's/GiB/1024/g')

    # Conta estados TCP da porta HTTP para observar fila e conexões estabelecidas.
    SS_OUT=$(docker exec "$ALVO" ss -tan 2>/dev/null || true)
    SYN_RECV=$(echo "$SS_OUT" | grep ":80 " | grep -c "SYN-RECV" || true)
    ESTAB=$(echo "$SS_OUT" | grep ":80 " | grep -c "ESTAB" || true)

    echo "${TS},${CPU},${MEM},${SYN_RECV},${ESTAB}" >> "$SAIDA"

    sleep 0.5
done