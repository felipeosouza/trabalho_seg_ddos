#!/bin/sh
set -eu

# Rede internal:true não tem gateway; adiciona rota on-link para o kernel
# conseguir enfileirar SYN-ACK de IPs forjados (SYN Flood).
ip route add default dev eth0 2>/dev/null || true

ln -sfnT /etc/nginx/mitigation/vulnerable.conf /etc/nginx/nginx.conf
nginx -t

exec nginx -g 'daemon off;'