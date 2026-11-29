set -euo pipefail

DURACAO="${1:?Uso: collect_resources.sh <duracao_segundos> <arquivo_saida>}"
SAIDA="${2:?Uso: collect_resources.sh <duracao_segundos> <arquivo_saida>}"

mkdir -p "$(dirname "$SAIDA")"
echo "timestamp,cpu_pct,mem_mb,syn_recv,established" > "$SAIDA"

INICIO=$(date +%s)
FIM=$((INICIO + DURACAO))

while [ "$(date +%s)" -lt "$FIM" ]; do
    TS=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)

    # CPU e RAM via docker stats (uma amostra sem stream)
    STATS=$(docker stats --no-stream --format '{{.CPUPerc}},{{.MemUsage}}' alvo 2>/dev/null || echo "0.00%,0MiB")
    CPU=$(echo "$STATS" | head -1 | cut -d',' -f1 | tr -d '%')
    MEM_RAW=$(echo "$STATS" | head -1 | cut -d',' -f2 | cut -d'/' -f1 | xargs)
    # Converte para MB (pode vir como MiB ou GiB)
    MEM=$(echo "$MEM_RAW" | sed 's/[^0-9.]//g')

    # Contagem de sockets TCP no container alvo
    SS_OUT=$(docker exec alvo ss -tan 2>/dev/null || echo "")
    SYN_RECV=$(echo "$SS_OUT" | grep -c "SYN-RECV" || true)
    ESTAB=$(echo "$SS_OUT" | grep -c "ESTAB" || true)

    echo "${TS},${CPU},${MEM},${SYN_RECV},${ESTAB}" >> "$SAIDA"

    sleep 1
done

echo "[collect_resources] finalizado, $(($(wc -l < "$SAIDA") - 1)) amostras"
