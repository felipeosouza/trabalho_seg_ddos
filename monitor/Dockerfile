FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        coreutils \
        bash \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /results

COPY scripts/collect_metrics.sh /scripts/collect_metrics.sh
COPY scripts/stop_metrics.sh /scripts/stop_metrics.sh

RUN chmod 0755 /scripts/collect_metrics.sh /scripts/stop_metrics.sh

VOLUME ["/results"]

# O container fica ocioso aguardando o disparo da coleta via
# "docker exec monitor /scripts/collect_metrics.sh ...", em paralelo ao
# ataque, conforme o modelo de orquestracao do run_experiments.sh do host.
CMD ["tail", "-f", "/dev/null"]
