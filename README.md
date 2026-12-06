# Laboratório de DoS/DDoS: defesas e experimentos

Projeto acadêmico para comparar a disponibilidade de um servidor HTTP sob ataques controlados e diferentes combinações de mitigação. O ambiente é composto por três containers: um servidor-alvo Nginx, um container gerador de tráfego/ataques e um monitor. Os dados coletados são usados para gerar relatórios em Markdown e texto.

> **Uso exclusivamente em laboratório autorizado.** Os scripts geram tráfego de ataque, incluindo pacotes SYN com endereços de origem aleatórios. Execute somente no ambiente isolado fornecido pelo Compose e nunca altere os IPs para atingir sistemas externos ou de terceiros.

## Conteúdo

- [Requisitos](#requisitos)
- [Configurações especiais do host](#configurações-especiais-do-host)
- [Build e inicialização do Docker](#build-e-inicialização-do-docker)
- [Execução dos experimentos e testes](#execução-dos-experimentos-e-testes)
- [Resultados](#resultados)
- [Defesas e cenários](#defesas-e-cenários)
- [Parar e remover o ambiente](#parar-e-remover-o-ambiente)
- [Segurança e limitações](#segurança-e-limitações)
- [Solução de problemas](#solução-de-problemas)
- [Estrutura do projeto](#estrutura-do-projeto)

## Requisitos

- Linux com Docker Engine e Docker Compose v2 (`docker compose`).
- Git, Bash e Python 3 no host.
- Permissão para executar comandos Docker e alterar temporariamente parâmetros `sysctl` do host (normalmente via `sudo`).
- Espaço em disco e recursos suficientes para construir e executar três imagens.

O Docker Desktop em macOS/Windows executa os containers dentro de uma VM Linux. Os comandos `sysctl` abaixo são configurações **do host Linux** e não devem ser executados no Terminal do macOS ou do Windows. Para este projeto, use um host Linux compatível; em ambientes virtualizados, o suporte a rede bridge, `sysctl`, nftables e containers privilegiados depende da configuração da VM e do runtime.

## Configurações especiais do host

Antes de subir os containers, registre os valores atuais e aplique, temporariamente, os parâmetros requeridos pelo laboratório:

```bash
sudo sysctl -w net.bridge.bridge-nf-call-iptables=0
sudo sysctl -w net.bridge.bridge-nf-call-ip6tables=0
sudo sysctl -w net.bridge.bridge-nf-call-arptables=0
sudo sysctl -w net.ipv4.conf.all.rp_filter=0
sudo sysctl -w net.ipv4.conf.default.rp_filter=0
```

Eles não são persistentes após uma reinicialização, salvo se forem gravados também em arquivos de configuração do sistema (o que **não é necessário** para este laboratório).

### O que essas opções mudam

- Os três parâmetros `net.bridge.bridge-nf-call-*` desativam a passagem de tráfego bridge pelo processamento correspondente do netfilter no host. Isso pode mudar a forma como regras de firewall do host veem tráfego entre interfaces bridge.
- `rp_filter=0` desativa a validação de caminho reverso de origem para interfaces existentes (`all`) e novas (`default`). Essa validação ajuda a rejeitar tráfego com origem incompatível e pode contribuir para proteção contra spoofing.
- As alterações têm escopo do host, não apenas dos containers. Outros containers, redes e serviços podem ser afetados enquanto estiverem ativas. Em particular, **não use um host compartilhado ou de produção** sem autorização e avaliação do impacto.
- Desativar essas proteções pode reduzir a segurança da rede. Use apenas em uma máquina/VM descartável e isolada, durante os experimentos; não as persista como configuração permanente.

Para consultar e guardar os valores anteriores antes da alteração:

```bash
sysctl net.bridge.bridge-nf-call-iptables \
       net.bridge.bridge-nf-call-ip6tables \
       net.bridge.bridge-nf-call-arptables \
       net.ipv4.conf.all.rp_filter \
       net.ipv4.conf.default.rp_filter
```

Ao terminar, restaure cada parâmetro para o valor que anotou, por exemplo:

```bash
sudo sysctl -w net.ipv4.conf.all.rp_filter=VALOR_ANTERIOR
```

Repita para os cinco parâmetros. Não assuma que o valor anterior era `1`: restaure os valores reais do seu host. Se a alteração não persistiu, uma reinicialização também volta a aplicar as configurações permanentes do sistema.

## Build e inicialização do Docker

Na raiz do repositório, construa as imagens e recrie os containers:

```bash
docker compose up -d --build --force-recreate
```

Esse comando constrói as imagens definidas em `alvo/`, `atacante/` e `monitor/`, cria a rede bridge interna do laboratório e inicia os serviços em segundo plano. Para conferir o estado:

```bash
docker compose ps
docker compose logs --tail=100
```

O servidor HTTP do alvo está disponível na rede interna do Compose em `http://172.25.0.10/`. A rede é `internal: true`, não publica portas no host e os endereços configurados são:

| Serviço | Endereço na rede do laboratório | Função |
|---|---:|---|
| `alvo` | `172.25.0.10` | Nginx e aplicação HTTP de teste |
| `atacante` | `172.25.0.20` | Ferramentas de geração de tráfego |
| `monitor` | `172.25.0.30` | Sondas HTTP para medir disponibilidade e latência |

O Compose limita CPU e memória dos containers. Os dados do monitor são gravados no diretório `results/` do host por meio de um volume compartilhado.

## Execução dos experimentos e testes

O repositório não contém uma suíte convencional de testes unitários ou de integração. Os testes funcionais são os experimentos automatizados abaixo. Execute-os **a partir da raiz do projeto**, com Docker ativo e os três containers iniciados.

### Pipeline completa

Executa os experimentos e, ao final, gera o relatório:

```bash
./run_full_pipeline.sh
```

Por padrão, executa dois tipos de ataque em seis cenários de defesa (12 experimentos). A duração configurada é de aproximadamente 13 minutos, além do tempo de inicialização e análise. A pipeline verifica os containers e se o alvo responde com HTTP 200; antes dos experimentos, apaga os resultados anteriores que correspondem aos padrões usados pelo projeto.

É possível limitar a pipeline a um dos ataques:

```bash
./run_full_pipeline.sh syn
./run_full_pipeline.sh slowloris
```

Para gerar novamente o relatório a partir dos CSVs existentes, sem executar ataques:

```bash
./run_full_pipeline.sh analyze
```

### Somente os experimentos

Para executar os testes sem a etapa de geração de relatório:

```bash
./run_experiments.sh
./run_experiments.sh syn
./run_experiments.sh slowloris
```

O script coleta métricas antes, durante e depois do ataque, mas a análise de disponibilidade filtra as amostras para a janela do ataque. Os parâmetros de duração, intervalo e cooldown estão definidos no início de `run_experiments.sh`.

### Ataques individuais (opcional)

O container atacante também permite disparar diretamente um ataque contra o alvo do laboratório:

```bash
docker exec atacante /scripts/run_attack.sh syn 172.25.0.10 45
docker exec atacante /scripts/run_attack.sh slowloris 172.25.0.10 45
```

O dispatcher também aceita `http`, mas esse tipo não faz parte da matriz automatizada atualmente. Para interromper processos de ataque residuais:

```bash
docker exec atacante /scripts/stop_attack.sh
```

## Resultados

Os dados brutos e os relatórios ficam em `results/`:

- `*__http.csv`: timestamp, código HTTP e tempo total de cada requisição do monitor.
- `*__resources.csv`: timestamp, CPU e memória do alvo, conexões `SYN_RECV` e `ESTABLISHED`.
- `*__window.txt`: início e fim da janela de ataque, usados para filtrar as métricas HTTP.
- `relatorio_completo.md` e `relatorio_completo.txt`: relatório de disponibilidade, latência e recursos.

Os arquivos de resultados são ignorados pelo Git, com exceção de `results/.gitkeep`.

## Defesas e cenários

Cada experimento combina um ataque com uma configuração aplicada ao alvo. O script `alvo/scripts/set_defenses.sh` aceita `--none`, `--firewall`, `--kernel`, `--hardening` e `--all`.

| Cenário | Medidas ativadas |
|---|---|
| `baseline` | Sem firewall, tuning de kernel ou hardening do Nginx |
| `only_firewall` | Regras nftables |
| `only_kernel` | SYN cookies e tuning de parâmetros TCP |
| `only_hardening` | Configuração hardened do Nginx |
| `inc_firewall_kernel` | Firewall e tuning de kernel |
| `full_defense` | Firewall, tuning de kernel e hardening do Nginx |

O script automatizado executa os ataques `syn` e `slowloris`, com duração de 45 segundos cada, e coleta as métricas por 55 segundos. Esses valores e os seis cenários estão definidos em `run_experiments.sh`.

## Parar e remover o ambiente

Parar e remover containers e rede do Compose:

```bash
docker compose down
```

Isso não remove as imagens nem os arquivos coletados em `results/`. Para reconstruir as imagens sem usar o cache:

```bash
docker compose build --no-cache
docker compose up -d --force-recreate
```

## Segurança e limitações

- Os ataques podem degradar ou indisponibilizar o alvo e consumir recursos do host. Embora a rede Compose seja interna e não publique portas, isso **não torna seguro** apontar os scripts para outros IPs. Mantenha os IPs e o tráfego restritos ao laboratório.
- O container `alvo` usa `privileged: true`, necessário no desenho atual para alterar parâmetros de rede e configurar nftables. Modo privilegiado concede permissões amplas ao container sobre o host; não use imagens ou alterações não confiáveis e não execute este ambiente em uma máquina de produção.
- O container `atacante` recebe a capability `NET_RAW` para gerar pacotes SYN. Os limites de CPU/memória são contenção, não uma garantia de isolamento ou de ausência de impacto.
- As configurações temporárias de `sysctl` no host reduzem controles de rede. Faça as alterações somente com autorização, registre os valores anteriores e restaure-os ao terminar.
- O monitor é autorizado por regras do firewall para que a medição de disponibilidade represente um cliente legítimo. Portanto, os resultados não representam necessariamente o acesso de todos os clientes possíveis.
- As medições dependem do host, kernel, Docker, recursos disponíveis e configuração da VM. Compare os cenários no mesmo ambiente e interprete os dados como resultados experimentais, não como benchmark universal.

## Solução de problemas

**A pipeline informa que um container não está rodando**

```bash
docker compose ps
docker compose logs --tail=100 alvo atacante monitor
```

Se necessário, recrie os serviços com `docker compose up -d --build --force-recreate`.

**O alvo não responde HTTP 200**

Confirme que os serviços estão ativos e examine `docker compose logs alvo monitor`. Verifique também se os parâmetros de rede necessários foram aplicados no host Linux e se a sub-rede `172.25.0.0/24` não conflita com outra rede Docker/local.

**Falha ao criar a rede ou definir `sysctl`**

Verifique se o host e o runtime permitem redes bridge, nftables e as opções de rede solicitadas no Compose. Em ambientes virtualizados, containers privilegiados e parâmetros de kernel podem não ser suportados ou podem exigir configuração adicional da VM. Não contorne as restrições usando um alvo externo.

**Erro de permissão em scripts**

Execute os scripts a partir da raiz do repositório com Bash, por exemplo `bash ./run_experiments.sh`. A pipeline completa já invoca o script de experimentos dessa forma.

## Estrutura do projeto

```text
.
├── docker-compose.yml
├── run_experiments.sh
├── run_full_pipeline.sh
├── alvo/
│   ├── Dockerfile
│   ├── firewall/
│   ├── html/
│   ├── nginx/
│   └── scripts/
├── atacante/
│   ├── Dockerfile
│   └── scripts/
├── monitor/
│   ├── Dockerfile
│   └── scripts/
├── scripts_host/
│   ├── analyze_results.py
│   └── collect_resources.sh
└── results/
```
