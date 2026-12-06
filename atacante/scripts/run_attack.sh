#!/bin/sh
# Encaminha os argumentos para o script específico e substitui o processo dispatcher.
# run_attack.sh - Dispatcher unico para iniciar qualquer ataque do container
# atacante, padronizando a chamada para o run_experiments.sh do host.
#
# Uso:
#   run_attack.sh <syn|slowloris|http> <alvo_ip> <duracao_segundos> [param_extra]
#
# Exemplos:
#   docker exec atacante /scripts/run_attack.sh syn 172.25.0.10 45
#   docker exec atacante /scripts/run_attack.sh syn 172.25.0.10 45 fast
#   docker exec atacante /scripts/run_attack.sh slowloris 172.25.0.10 45 500
set -eu

TIPO="${1:?Uso: run_attack.sh <syn|slowloris|http> <alvo_ip> <duracao_segundos> [param_extra]}"
shift

case "$TIPO" in
    syn)
        exec /scripts/attack_syn.sh "$@"
        ;;
    slowloris)
        exec /scripts/attack_slowloris.sh "$@"
        ;;
    http)
        # Ataque de responsabilidade de outro integrante do grupo.
        exec /scripts/attack_http.sh "$@"
        ;;
    *)
        echo "Erro: tipo de ataque desconhecido '${TIPO}' (use syn, slowloris ou http)" >&2
        exit 2
        ;;
esac
