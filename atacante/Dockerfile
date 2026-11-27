FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        hping3 \
        slowhttptest \
        wrk \
        iproute2 \
        procps \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY scripts/attack_syn.sh /scripts/attack_syn.sh
COPY scripts/attack_slowloris.sh /scripts/attack_slowloris.sh
COPY scripts/attack_http.sh /scripts/attack_http.sh
COPY scripts/run_attack.sh /scripts/run_attack.sh
COPY scripts/stop_attack.sh /scripts/stop_attack.sh

RUN chmod 0755 \
    /scripts/attack_syn.sh \
    /scripts/attack_slowloris.sh \
    /scripts/attack_http.sh \
    /scripts/run_attack.sh \
    /scripts/stop_attack.sh

# O container fica ocioso (tail -f) aguardando o disparo dos ataques via
# "docker exec atacante /scripts/run_attack.sh ...", conforme o modelo de
# orquestração usado pelo run_experiments.sh do host.
CMD ["tail", "-f", "/dev/null"]
