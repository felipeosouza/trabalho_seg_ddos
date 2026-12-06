#!/bin/sh
# Interrompe o coletor dentro do container sem parar o serviço monitor.
# stop_metrics.sh - Interrompe uma coleta de metricas em execucao no
# container monitor, para uso manual se o teste precisar ser abortado antes
# do tempo configurado em collect_metrics.sh.
set -eu

echo "[stop_metrics] encerrando coleta em execucao..."
pkill -INT -f collect_metrics.sh 2>/dev/null || true
sleep 1
pkill -KILL -f collect_metrics.sh 2>/dev/null || true
echo "[stop_metrics] concluido"
