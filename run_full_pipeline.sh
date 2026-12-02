#!/usr/bin/env bash
# run_full_pipeline.sh — Roda TUDO automatizado:
#   1. Verifica que os containers estão rodando
#   2. Executa todos os experimentos (2 ataques × 6 cenários)
#   3. Gera o relatório com tabelas prontas para o trabalho
#
# Uso:
#   ./run_full_pipeline.sh              # Tudo (≈13 min)
#   ./run_full_pipeline.sh syn          # Só SYN Flood (≈6 min)
#   ./run_full_pipeline.sh slowloris    # Só Slowloris (≈6 min)
#   ./run_full_pipeline.sh analyze      # Só gerar relatório (sem rodar testes)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

FILTRO="${1:-all}"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   Pipeline Completa — Laboratório DoS/DDoS              ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# ─── Passo 0: Verificar containers ─────────────────────────────
if [ "$FILTRO" != "analyze" ]; then
    echo "[pipeline] Verificando containers..."

    for container in alvo atacante monitor; do
        if ! docker inspect --format='{{.State.Running}}' "$container" 2>/dev/null | grep -q "true"; then
            echo ""
            echo "ERRO: Container '$container' não está rodando!"
            echo "Execute primeiro:"
            echo "  docker compose down"
            echo "  docker compose build --no-cache"
            echo "  docker compose up -d"
            echo ""
            exit 1
        fi
    done

    echo "[pipeline] ✅ Todos os containers estão rodando."
    echo ""

    # Verificar que o alvo responde (com retry caso o Nginx ainda esteja subindo)
    echo "[pipeline] Testando acesso ao alvo..."
    HTTP_CODE="000"
    for _ in $(seq 1 10); do
        HTTP_CODE=$(docker exec monitor curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://172.25.0.10/ 2>/dev/null || true)
        [ "$HTTP_CODE" = "200" ] && break
        sleep 1
    done
    if [ "$HTTP_CODE" != "200" ]; then
        echo "ERRO: O alvo não respondeu HTTP 200 (recebido: ${HTTP_CODE:-000})"
        docker exec monitor curl -v --max-time 3 http://172.25.0.10/ >/dev/null || true
        exit 1
    fi
    echo "[pipeline] ✅ Alvo respondendo HTTP 200."
    echo ""

    # ─── Passo 1: Limpar resultados anteriores ──────────────────
    echo "[pipeline] Limpando resultados anteriores..."
    rm -f results/*__http.csv results/*__resources.csv results/*__window.txt
    rm -f results/relatorio_completo.md results/relatorio_completo.txt
    echo "[pipeline] ✅ Resultados limpos."
    echo ""

    # ─── Passo 2: Rodar experimentos ────────────────────────────
    INICIO=$(date +%s)

    echo "[pipeline] Iniciando experimentos..."
    echo ""
    bash ./run_experiments.sh "$FILTRO"

    FIM=$(date +%s)
    TEMPO=$((FIM - INICIO))
    MINUTOS=$((TEMPO / 60))
    SEGUNDOS=$((TEMPO % 60))
    echo ""
    echo "[pipeline] ⏱️  Experimentos concluídos em ${MINUTOS}m ${SEGUNDOS}s"
    echo ""
fi

# ─── Passo 3: Gerar relatório ──────────────────────────────────
echo "[pipeline] Gerando relatório..."
echo ""
python3 scripts_host/analyze_results.py ./results

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   Pipeline concluída com sucesso!                       ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║                                                         ║"
echo "║   Arquivos gerados:                                     ║"
echo "║   📄 results/relatorio_completo.md  (para o relatório)  ║"
echo "║   📄 results/relatorio_completo.txt (para o terminal)   ║"
echo "║   📊 results/*__http.csv            (dados brutos)      ║"
echo "║   📊 results/*__resources.csv       (dados brutos)      ║"
echo "║                                                         ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
