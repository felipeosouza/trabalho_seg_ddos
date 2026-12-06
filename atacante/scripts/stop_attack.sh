#!/bin/sh
# Envia primeiro SIGINT para encerramento normal e usa SIGKILL como último recurso.
# stop_attack.sh - Interrompe imediatamente qualquer ataque em execucao no
# container atacante (hping3, slowhttptest ou wrk), para uso manual ou pelo
# run_experiments.sh em caso de limpeza entre cenarios.
#
# Uso:
#   stop_attack.sh
set -eu

echo "[stop_attack] encerrando processos de ataque em execucao..."

pkill -INT hping3        2>/dev/null || true
pkill -INT slowhttptest  2>/dev/null || true
pkill -INT wrk           2>/dev/null || true

sleep 1

# Garante que nada sobrou vivo (SIGKILL como ultimo recurso).
pkill -KILL hping3        2>/dev/null || true
pkill -KILL slowhttptest  2>/dev/null || true
pkill -KILL wrk           2>/dev/null || true

echo "[stop_attack] concluido"
