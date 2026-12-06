#!/bin/sh
set -eu

# A bridge é interna; a rota on-link permite responder aos SYNs simulados com origem aleatória.
# Rede internal:true não tem gateway; adiciona rota on-link para o kernel
# conseguir enfileirar SYN-ACK de IPs forjados (SYN Flood).
ip route add default dev eth0 2>/dev/null || true

# Começa sempre sem hardening; o pipeline escolhe as variantes em cada cenário.
ln -sfnT /etc/nginx/mitigation/vulnerable.conf /etc/nginx/nginx.conf
nginx -t

# Mantém o processo principal em foreground para o container acompanhar sua vida útil.
exec nginx -g 'daemon off;'