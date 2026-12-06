FROM debian:bookworm-slim

# curl executa as sondas HTTP; Bash/coreutils dão suporte aos scripts de coleta.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        coreutils \
        bash \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /results

# Scripts para coletar métricas e interromper uma coleta manualmente.
COPY scripts/collect_metrics.sh /scripts/collect_metrics.sh
COPY scripts/stop_metrics.sh /scripts/stop_metrics.sh

RUN chmod 0755 /scripts/collect_metrics.sh /scripts/stop_metrics.sh

VOLUME ["/results"]

# O monitor permanece disponível para docker exec durante cada experimento.
# O container fica ocioso aguardando o disparo da coleta via
# "docker exec monitor /scripts/collect_metrics.sh ...", em paralelo ao
# ataque, conforme o modelo de orquestracao do run_experiments.sh do host.
CMD ["tail", "-f", "/dev/null"]
