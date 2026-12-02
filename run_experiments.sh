#!/usr/bin/env bash
# run_experiments.sh - Automação completa: 2 ataques × 6 cenários de defesa.
#
# Uso:
#   ./run_experiments.sh              # roda TODOS os ataques e cenários
#   ./run_experiments.sh syn          # filtra só SYN Flood
#   ./run_experiments.sh slowloris    # filtra só Slowloris
#
# Requisitos:
#   - docker compose up -d (containers alvo, atacante, monitor rodando)
#   - Executar a partir da raiz do projeto (trabalho_seg_ddos/)
set -euo pipefail

# ─── Configuração ───────────────────────────────────────────────────
ALVO_IP="172.25.0.10"
DURACAO_ATAQUE=45          # segundos de ataque
DURACAO_COLETA=55          # segundos de coleta total (pré + ataque + pós)
INTERVALO_COLETA=0.5       # segundos entre amostras do monitor
PRE_ATAQUE=5               # segundos de coleta antes do ataque começar
COOLDOWN=10                # segundos de descanso entre cenários
RESULTS_DIR="./results"

# ─── Ataques e cenários ────────────────────────────────────────────
ATAQUES="syn slowloris"

# Nome do cenário | Flags para set_defenses.sh
CENARIOS=(
    "baseline|--none"
    "only_firewall|--firewall"
    "only_kernel|--kernel"
    "only_hardening|--hardening"
    "inc_firewall_kernel|--firewall --kernel"
    "full_defense|--all"
)

# ─── Filtro opcional de ataque ──────────────────────────────────────
FILTRO="${1:-all}"
case "$FILTRO" in
    all)
        ATAQUES="syn slowloris"
        ;;
    syn|slowloris)
        ATAQUES="$FILTRO"
        ;;
    *)
        echo "Erro: filtro inválido '$FILTRO' (use all, syn ou slowloris)" >&2
        exit 2
        ;;
esac

mkdir -p "$RESULTS_DIR"

echo "============================================================"
echo "  Laboratório DoS/DDoS — Experimentos Automatizados"
echo "  Ataques: $ATAQUES"
echo "  Cenários: ${#CENARIOS[@]}"
echo "  Duração por teste: ${DURACAO_COLETA}s coleta, ${DURACAO_ATAQUE}s ataque"
echo "============================================================"
echo ""

TOTAL=0
CONCLUIDOS=0

# Conta o total de testes
for ataque in $ATAQUES; do
    for _ in "${CENARIOS[@]}"; do
        TOTAL=$((TOTAL + 1))
    done
done

for ataque in $ATAQUES; do
    for cenario_line in "${CENARIOS[@]}"; do
        IFS='|' read -r CENARIO FLAGS <<< "$cenario_line"
        CONCLUIDOS=$((CONCLUIDOS + 1))

        CSV_HTTP="/results/${ataque}__${CENARIO}__http.csv"
        CSV_HTTP_HOST="${RESULTS_DIR}/${ataque}__${CENARIO}__http.csv"
        CSV_RES="${RESULTS_DIR}/${ataque}__${CENARIO}__resources.csv"

        echo "────────────────────────────────────────────────────────────"
        echo "  [$CONCLUIDOS/$TOTAL] Ataque: $ataque | Cenário: $CENARIO"
        echo "  Flags: $FLAGS"
        echo "────────────────────────────────────────────────────────────"

        # 1. Parar ataques residuais
        docker exec atacante /scripts/stop_attack.sh 2>/dev/null || true

        # 2. Configurar defesas
        # shellcheck disable=SC2086
        docker exec alvo /scripts/set_defenses.sh $FLAGS

        # 3. Resetar estado (conntrack, nginx reload)
        docker exec alvo /scripts/reset_state.sh

        # 4. Iniciar coleta de métricas HTTP (monitor) em background
        docker exec monitor /scripts/collect_metrics.sh \
            "http://${ALVO_IP}/" "$DURACAO_COLETA" "$INTERVALO_COLETA" "$CSV_HTTP" &
        PID_METRICS=$!

        # 5. Iniciar coleta de recursos do host em background
        bash ./scripts_host/collect_resources.sh "$DURACAO_COLETA" "$CSV_RES" &
        PID_RESOURCES=$!

        # 6. Esperar fase pré-ataque
        echo "[run] Fase pré-ataque (${PRE_ATAQUE}s)..."
        sleep "$PRE_ATAQUE"
        T_INICIO=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)

        # 7. Disparar ataque
        echo "[run] Iniciando ataque '$ataque' por ${DURACAO_ATAQUE}s..."
        docker exec atacante /scripts/run_attack.sh "$ataque" "$ALVO_IP" "$DURACAO_ATAQUE" &
        PID_ATTACK=$!

        # 8. Aguardar término do ataque
        wait "$PID_ATTACK" 2>/dev/null || true
        echo "[run] Ataque finalizado."
        T_FIM=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
        echo "$T_INICIO,$T_FIM" > "${RESULTS_DIR}/${ataque}__${CENARIO}__window.txt"

        # 9. Aguardar término das coletas
        wait "$PID_METRICS" || echo "[run] AVISO: coleta HTTP retornou erro ($?)"
        wait "$PID_RESOURCES" || echo "[run] AVISO: coleta de recursos retornou erro ($?)"
        echo "[run] Coletas finalizadas."

        # 10. Garantir limpeza
        docker exec atacante /scripts/stop_attack.sh 2>/dev/null || true

        echo "[run] Resultados salvos em:"
        echo "       HTTP:      $CSV_HTTP_HOST"
        echo "       Recursos:  $CSV_RES"
        echo ""

        # 11. Cooldown entre cenários
        if [ "$CONCLUIDOS" -lt "$TOTAL" ]; then
            echo "[run] Cooldown (${COOLDOWN}s)..."
            sleep "$COOLDOWN"
        fi
    done
done

echo ""
echo "============================================================"
echo "  Todos os $TOTAL experimentos concluídos!"
echo "  Resultados em: $RESULTS_DIR/"
echo "============================================================"
