#!/bin/sh
set -eu

# Flags independentes permitem comparar cada camada e suas combinações.
NGINX_MIT=/etc/nginx/mitigation
NFT_TABLE=ddos_mitigation
NFT_FILE=/etc/mitigation/rules_on.nft

FIREWALL=0
HARDENING=0
KERNEL=0

# Se nenhum argumento for passado, assume --none
if [ "$#" -eq 0 ]; then
    set -- "--none"
fi

for arg in "$@"; do
    case "$arg" in
        --none)
            FIREWALL=0
            HARDENING=0
            KERNEL=0
            ;;
        --firewall)
            FIREWALL=1
            ;;
        --hardening)
            HARDENING=1
            ;;
        --kernel)
            KERNEL=1
            ;;
        --all)
            FIREWALL=1
            HARDENING=1
            KERNEL=1
            ;;
        *)
            echo "Flag inválida: $arg" >&2
            exit 2
            ;;
    esac
done

# 1. Alterna SYN cookies e fila/retries TCP para contrastar baseline e mitigação.
if [ "$KERNEL" -eq 1 ]; then
    echo "[set_defenses] Ativando proteção de Kernel (SYN Cookies + tuning TCP)..."
    sysctl -w net.ipv4.tcp_syncookies=1          >/dev/null
    sysctl -w net.ipv4.tcp_max_syn_backlog=2048   >/dev/null
    sysctl -w net.ipv4.tcp_synack_retries=2       >/dev/null
else
    echo "[set_defenses] Kernel vulnerável (SYN Cookies desativados)."
    sysctl -w net.ipv4.tcp_syncookies=0           >/dev/null
    sysctl -w net.ipv4.tcp_max_syn_backlog=32     >/dev/null
    sysctl -w net.ipv4.tcp_synack_retries=5       >/dev/null
fi

# 2. Recria a tabela da aplicação para não acumular regras entre cenários.
nft delete table inet "$NFT_TABLE" 2>/dev/null || true
if [ "$FIREWALL" -eq 1 ]; then
    echo "[set_defenses] Ativando Firewall (nftables)..."
    nft -f "$NFT_FILE"
else
    echo "[set_defenses] Firewall desativado."
fi

# 3. Seleciona o arquivo Nginx correspondente sem reconstruir o container.
if [ "$HARDENING" -eq 1 ]; then
    echo "[set_defenses] Ativando Hardening do Nginx..."
    ln -sfnT "$NGINX_MIT/hardened.conf" /etc/nginx/nginx.conf
else
    echo "[set_defenses] Nginx Vulnerável."
    ln -sfnT "$NGINX_MIT/vulnerable.conf" /etc/nginx/nginx.conf
fi

# Valida antes do reload para evitar ativar uma configuração inválida.
nginx -t
nginx -s reload