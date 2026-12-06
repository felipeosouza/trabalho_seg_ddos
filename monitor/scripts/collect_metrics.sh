#!/bin/bash
# Emite cinco sondas simultâneas por ciclo para registrar disponibilidade e latência.
# collect_metrics.sh - Simula um cliente legitimo fazendo requisicoes
# periodicas ao alvo durante a janela de teste, medindo disponibilidade
# (codigo HTTP) e latencia, independente do que o container atacante
# esteja fazendo.
#
# Uso:
#   collect_metrics.sh <alvo_url> <duracao_segundos> [intervalo_segundos] [arquivo_saida]
#
# Exemplo:
#   docker exec monitor /scripts/collect_metrics.sh http://172.25.0.10/ 60 0.5 \
#       /results/syn_flood__baseline__http.csv
#
# Formato do CSV gerado (conforme roteiro de implementacao):
#   timestamp,http_code,time_total_s
set -eu

ALVO_URL="${1:?Uso: collect_metrics.sh <alvo_url> <duracao_segundos> [intervalo_segundos] [arquivo_saida]}"
DURACAO="${2:?Uso: collect_metrics.sh <alvo_url> <duracao_segundos> [intervalo_segundos] [arquivo_saida]}"
INTERVALO="${3:-0.5}"
TIMESTAMP_DEFAULT="$(date +%Y%m%d_%H%M%S)"
SAIDA="${4:-/results/monitor__${TIMESTAMP_DEFAULT}__http.csv}"

mkdir -p "$(dirname "$SAIDA")"

echo "timestamp,http_code,time_total_s" > "$SAIDA"

echo "[collect_metrics] alvo=${ALVO_URL} duracao=${DURACAO}s intervalo=${INTERVALO}s saida=${SAIDA}"

INICIO=$(date +%s)
FIM=$((INICIO + DURACAO))

while [ "$(date +%s)" -lt "$FIM" ]; do
    TS=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)

    # Dispara 5 requisições simultâneas
    for i in $(seq 1 5); do
        (
            LINHA=$(curl --silent --show-error --output /dev/null \
                --max-time 3 \
                --write-out '%{http_code},%{time_total}' \
                "${ALVO_URL}" 2>/dev/null) || LINHA="000,3.0"
            echo "${TS},${LINHA}" >> "$SAIDA"
        ) &
    done
    wait

    sleep "${INTERVALO}"
done

echo "[collect_metrics] finalizado, $(($(wc -l < "$SAIDA") - 1)) amostras registradas"
