FROM debian:bookworm-slim

# Instala uma ferramenta para cada carga usada no laboratório e utilitários de rede.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        hping3 \
        slowhttptest \
        wrk \
        iproute2 \
        procps \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Os ataques ficam separados por tipo; run_attack.sh oferece uma interface única.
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

# O container aguarda docker exec; os ataques são disparados pelo host sob demanda.
# O container fica ocioso (tail -f) aguardando o disparo dos ataques via
# "docker exec atacante /scripts/run_attack.sh ...", conforme o modelo de
# orquestração usado pelo run_experiments.sh do host.
CMD ["tail", "-f", "/dev/null"]
