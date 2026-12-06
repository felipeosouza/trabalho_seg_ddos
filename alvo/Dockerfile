FROM nginx:stable

# Ferramentas de rede necessárias para aplicar/inspecionar as defesas no container.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        conntrack \
        iproute2 \
        nftables \
        procps \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /etc/nginx/mitigation \
    && mkdir -p /etc/mitigation \
    && rm -f /etc/nginx/conf.d/default.conf

# Mantém as variantes de configuração disponíveis para troca sem reconstruir a imagem.
COPY html/ /usr/share/nginx/html/
COPY nginx/vulnerable.conf /etc/nginx/mitigation/vulnerable.conf
COPY nginx/hardened.conf /etc/nginx/mitigation/hardened.conf
COPY firewall/rules_on.nft /etc/mitigation/rules_on.nft
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY scripts/set_defenses.sh /scripts/set_defenses.sh
COPY scripts/reset_state.sh /scripts/reset_state.sh

# Os scripts são chamados pelo pipeline via docker exec.
RUN chmod 0755 \
    /usr/local/bin/entrypoint.sh \
    /scripts/set_defenses.sh \
    /scripts/reset_state.sh

# O entrypoint seleciona a configuração baseline e mantém o Nginx em primeiro plano.
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
