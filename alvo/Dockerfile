FROM nginx:stable

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        conntrack \
        iproute2 \
        nftables \
        procps \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /etc/nginx/mitigation \
    && rm -f /etc/nginx/conf.d/default.conf

COPY html/ /usr/share/nginx/html/
COPY nginx/vulnerable.conf /etc/nginx/mitigation/vulnerable.conf
COPY scripts/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY scripts/set_defenses.sh /scripts/set_defenses.sh
COPY scripts/reset_state.sh /scripts/reset_state.sh

RUN chmod 0755 \
    /usr/local/bin/entrypoint.sh \
    /scripts/set_defenses.sh \
    /scripts/reset_state.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
