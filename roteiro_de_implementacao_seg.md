# Roteiro de Implementação — Laboratório de DoS/DDoS e Mitigação

Este documento define a arquitetura, a estrutura inicial de pastas e o passo a passo de desenvolvimento do laboratório isolado de testes de negação de serviço (**DoS/DDoS**) e suas contramedidas.

> **Aviso de escopo:** Todo o ambiente roda localmente em uma rede Docker `bridge` isolada (`172.25.0.0/24`), sem roteamento para a internet ou para a rede local da máquina hospedeira. Os ataques têm finalidade exclusivamente acadêmica e controlada.

---

## 1. Visão Geral do Experimento

O projeto avalia o impacto de **3 tipos de ataque** sob **6 cenários de defesa** (baseline, proteções isoladas e proteções incrementais):

* **Ataques testados:**
  1. **SYN Flood (`hping3`):** exaustão de estado na camada de transporte (fila `SYN_RECV` do TCP).
  2. **Slowloris (`slowhttptest`):** ataque *low-and-slow* na camada de aplicação (esgota *workers*/conexões do servidor web com pouca banda).
  3. **HTTP Flood (`wrk`):** alto volume de requisições HTTP completas por segundo na camada de aplicação.
* **Camadas de mitigação (da mais externa para a mais interna):**
  1. **Firewall (`nftables`):** filtragem de pacotes, *rate limiting* de `SYN` e limite de conexões simultâneas por IP (L3/L4).
  2. **Kernel (`sysctl`):** `tcp_syncookies` e ajuste de filas/retentativas TCP (L4).
  3. **Hardening do Servidor Web (`Nginx`):** *timeouts* curtos para cabeçalhos/corpo, limite de requisições (`limit_req`) e conexões (`limit_conn`) por IP (L7).
* **Métricas coletadas (Antes vs. Depois):**
  * **Disponibilidade (%):** taxa de respostas `HTTP 200` obtidas por um cliente legítimo durante o ataque.
  * **Tempo de resposta (ms/s):** latência média e percentil 95 (p95) das requisições legítimas.
  * **Uso de recursos no alvo:** CPU (%), RAM (MB) e quantidade de conexões TCP (`SYN_RECV` e `ESTABLISHED`).

---

## 2. Estrutura de Arquivos Proposta

Todos os arquivos abaixo devem existir desde o início do projeto (mesmo que inicialmente vazios ou como esqueletos), para que todos os integrantes conheçam exatamente onde cada configuração e script de automação será adicionado ao longo das etapas.

```text
trabalho_seg_ddos/
├── docker-compose.yml                # Rede isolada, IPs fixos e limites de CPU/RAM
├── run_experiments.sh                # Automação final no host (todos os ataques x cenários)
├── README.md                         # Instruções rápidas de execução do projeto
│
├── alvo/                             # Container Servidor Web + Defesas (172.25.0.10)
│   ├── Dockerfile                    # Imagem base com Nginx, nftables, iproute2, conntrack
│   ├── html/
│   │   └── index.html                # Página estática simples servida pelo Nginx
│   ├── nginx/
│   │   ├── vulnerable.conf           # Perfil baseline (sem hardening, vulnerável para testes)
│   │   └── hardened.conf             # Perfil endurecido (timeouts curtos, limit_req, limit_conn)
│   ├── firewall/
│   │   └── rules_on.nft              # Regras nftables (rate limit SYN, connlimit, drop invalid)
│   └── scripts/
│       ├── entrypoint.sh             # Sobe o Nginx e mantém o container ativo
│       ├── set_defenses.sh           # Controlador dinâmico de defesas via flags
│       └── reset_state.sh            # Limpa estado (conntrack, sockets e restart do Nginx)
│
├── atacante/                         # Container Gerador de Ataques (172.25.0.20)
│   ├── Dockerfile                    # Instala hping3, slowhttptest e wrk
│   └── scripts/
│       ├── attack_syn.sh             # Execução padronizada de SYN Flood (hping3)
│       ├── attack_slowloris.sh       # Execução padronizada de Slowloris (slowhttptest)
│       └── attack_http.sh            # Execução padronizada de HTTP Flood (wrk)
│
├── monitor/                          # Container Cliente Legítimo (172.25.0.30)
│   ├── Dockerfile                    # Instala curl e utilitários para medição de latência
│   └── scripts/
│       └── collect_metrics.sh        # Mede HTTP status e tempo de resposta durante o ataque
│
├── scripts_host/                     # Utilitários executados na máquina hospedeira
│   ├── collect_resources.sh          # Coleta CPU/RAM (docker stats) e sockets (ss) do alvo
│   └── analyze_results.py            # Consolida CSVs em tabela comparativa e gera gráficos
│
└── results/                          # Diretório de saída dos CSVs e gráficos gerados
    └── .gitkeep
```

---

## 3. Roteiro de Implementação por Etapas

As etapas foram ordenadas para construir primeiro um **ambiente funcional e mensurável (sem proteções)** e, em seguida, adicionar **uma camada de defesa por vez**, integrando cada nova proteção ao mecanismo de automação via flags.

---

### Etapa 1 — Implementação do Servidor Alvo e Rede Isolada

* **Motivação:** Precisamos de um alvo controlado, reproduzível e com recursos intencionalmente restritos. Em computadores modernos, um Nginx sem limites de CPU/RAM e com muitos *workers* suporta cargas altas e pode acabar travando a máquina física antes de cair. Limitar o container garante que os ataques gerem degradação visível e segura.
* **O que deve ser feito:**
  1. Configurar no `docker-compose.yml` uma rede `bridge` isolada (`172.25.0.0/24`) e o serviço `alvo` com IP fixo `172.25.0.10`.
  2. Aplicar limites rígidos de hardware no `alvo` (ex.: `cpus: '0.5'` e `memory: '128M'`) e permissão `privileged: true` (necessária para alterar parâmetros de kernel via `sysctl -w` e manipular `nftables`/`conntrack` em tempo de execução sem recriar o container).
  3. Criar `alvo/Dockerfile` instalando `nginx`, `nftables`, `iproute2` (para o comando `ss`), `conntrack` e `procps`.
  4. Criar uma página leve em `alvo/html/index.html`.
  5. Configurar `alvo/nginx/vulnerable.conf` de forma deliberadamente permissiva e suscetível: `worker_connections` baixo (ex.: `64` ou `128`, para tornar o esgotamento pelo Slowloris evidente), `client_header_timeout` alto (ex.: `60s`) e sem diretivas de *rate limiting*.
  6. Implementar `alvo/scripts/entrypoint.sh` para iniciar o servidor com o perfil vulnerável por padrão.
* **Mudanças nos arquivos de automação:**
  * `alvo/scripts/set_defenses.sh`: criar o esqueleto inicial do parser de argumentos aceitando `--none` (aponta o symlink `/etc/nginx/nginx.conf` para `vulnerable.conf`).
  * `alvo/scripts/reset_state.sh`: implementar a rotina básica de reinício limpo do Nginx (`nginx -s stop && nginx`) para encerrar conexões pendentes entre execuções.
* **Critério de validação:** Subir o container `alvo` e confirmar resposta `HTTP 200` acessando `http://172.25.0.10/` de dentro da rede Docker.

---

### Etapa 2 — Implementação do Container Atacante

* **Motivação:** Para que a comparação "Antes vs. Depois" seja justa, os ataques precisam ser executados sempre com os mesmos parâmetros (duração, taxa, número de conexões). Encapsular cada ferramenta em um script próprio evita erros manuais durante as coletas e facilita o acionamento automático.
* **O que deve ser feito:**
  1. Criar `atacante/Dockerfile` instalando `hping3`, `slowhttptest` e `wrk`.
  2. Registrar o serviço `atacante` no `docker-compose.yml` com IP fixo `172.25.0.20` e `cap_add: [NET_RAW]` (obrigatório para o `hping3` enviar pacotes TCP brutos).
  3. Implementar `atacante/scripts/attack_syn.sh`: dispara `hping3 -S -p 80 --flood --rand-source` limitado por `timeout`.
  4. Implementar `atacante/scripts/attack_slowloris.sh`: dispara `slowhttptest` em modo *Slow Headers* (`-H`) abrindo conexões suficientes para exceder o `worker_connections` do Nginx vulnerável (ex.: `-c 500`).
  5. Implementar `atacante/scripts/attack_http.sh`: dispara `wrk` com múltiplas threads e conexões simultâneas (ex.: `-t4 -c200`) gerando alto volume de requisições `GET /`.
* **Mudanças nos arquivos de automação:**
  * Padronizar a assinatura dos três scripts (`<script>.sh <alvo_ip> <duracao_segundos>`) para que o futuro script do host consiga invocar qualquer ataque de forma uniforme.
* **Critério de validação:** Executar manualmente cada um dos 3 scripts contra o `alvo` vulnerável e observar a perda de responsividade do Nginx durante o ataque, seguida de recuperação após o encerramento.

---

### Etapa 3 — Implementação do Monitor e Coleta de Métricas

* **Motivação:** Sem métricas estruturadas, não há como provar o efeito do ataque nem quantificar o ganho das defesas. O container `monitor` representa um **usuário legítimo** (com IP próprio, diferente do atacante) tentando acessar o site continuamente durante o ataque, enquanto o script no host captura a saúde interna do servidor.
* **O que deve ser feito:**
  1. Criar `monitor/Dockerfile` com `curl` e utilitários básicos (`bash`, `coreutils`).
  2. Registrar o serviço `monitor` no `docker-compose.yml` com IP fixo `172.25.0.30` e montar o volume `./results:/results`.
  3. Implementar `monitor/scripts/collect_metrics.sh`: durante a janela de teste (ex.: 45s ou 60s), envia requisições HTTP periódicas (ex.: a cada `0.5s`, com `--max-time 3`) para `http://172.25.0.10/`, registrando em CSV: `timestamp,http_code,time_total_s`.
  4. Implementar `scripts_host/collect_resources.sh`: rodando em paralelo no host a cada `1s`, coleta CPU e RAM via `docker stats --no-stream alvo` e contagem de sockets via `docker exec alvo ss -tan` (separando estados `SYN-RECV` e `ESTAB`), salvando em CSV em `./results/`.
* **Mudanças nos arquivos de automação:**
  * Definir o padrão oficial de nomenclatura dos resultados gerados:
    * `results/<ataque>__<cenario>__http.csv`
    * `results/<ataque>__<cenario>__resources.csv`
* **Critério de validação:** Rodar um teste completo de baseline manualmente (1 ataque + monitor + coletor de recursos) e verificar se os CSVs estão preenchidos corretamente e refletem queda de `HTTP 200` e aumento de latência/recursos.

---

### Etapa 4 — Defesa 1: Ajustes de Kernel (`sysctl`)

* **Motivação:** É a primeira linha de defesa interna da pilha TCP/IP contra o **SYN Flood**. Ativar *SYN Cookies* evita que o kernel aloque memória para conexões meio-abertas falsas, mantendo a fila disponível para clientes reais mesmo sob enxurrada de pacotes `SYN`.
* **O que deve ser feito:**
  1. Definir os parâmetros do modo **vulnerável** (importantes porque o Linux ativa *SYN Cookies* por padrão — sem desligá-los no baseline, o SYN Flood pode não surtir efeito):
     * `net.ipv4.tcp_syncookies = 0`
     * `net.ipv4.tcp_max_syn_backlog = 128`
     * `net.ipv4.tcp_synack_retries = 5`
  2. Definir os parâmetros do modo **protegido**:
     * `net.ipv4.tcp_syncookies = 1`
     * `net.ipv4.tcp_max_syn_backlog = 2048`
     * `net.ipv4.tcp_synack_retries = 2`
* **Mudanças nos arquivos de automação:**
  * `alvo/scripts/set_defenses.sh`: adicionar a flag `--kernel`. Quando presente, aplica os valores protegidos via `sysctl -w`; quando ausente, restaura obrigatoriamente os valores vulneráveis.
* **Critério de validação:** Testar `--none` vs. `--kernel` contra o SYN Flood e confirmar que a fila `SYN_RECV` deixa de travar novas conexões legítimas (enquanto Slowloris e HTTP Flood continuam derrubando o servidor).

---

### Etapa 5 — Defesa 2: Firewall na Borda (`nftables`)

* **Motivação:** O firewall atua na camada mais externa do servidor (L3/L4), descartando tráfego abusivo **antes** que ele consuma memória do kernel ou processos do Nginx. Permite limitar a taxa de novos pacotes `SYN` e bloquear um mesmo IP que abra dezenas de conexões TCP simultâneas (cortando o Slowloris na raiz).
* **O que deve ser feito:**
  1. Escrever `alvo/firewall/rules_on.nft` utilizando uma tabela dedicada (ex.: `table inet ddos_mitigation`), evitando conflito com regras internas de rede do Docker.
  2. Incluir regras para a porta 80:
     * Descarte de pacotes com estado inválido (`ct state invalid drop`).
     * *Rate limiting* de novos pacotes `SYN` (usando `limit rate` ou conjunto dinâmico `meter` por IP de origem).
     * Limite de conexões TCP simultâneas por IP de origem (`ct count over <N> drop`), calibrado para barrar o `atacante` (centenas de sockets) sem afetar o `monitor` (1–2 sockets).
* **Mudanças nos arquivos de automação:**
  * `alvo/scripts/set_defenses.sh`: adicionar a flag `--firewall`. No início da execução, sempre executa `nft delete table inet ddos_mitigation 2>/dev/null || true` para limpar o estado anterior; se `--firewall` estiver ativo, carrega `nft -f /etc/mitigation/rules_on.nft`.
  * `alvo/scripts/reset_state.sh`: adicionar `conntrack -F` para limpar a tabela de rastreamento de conexões entre iterações e impedir que bloqueios de um teste contaminem o próximo.
* **Critério de validação:** Testar `--firewall` isoladamente e verificar redução drástica no impacto de Slowloris (via `ct count`) e SYN Flood (via rate limit de `SYN`).

---

### Etapa 6 — Defesa 3: Hardening do Servidor Web (`Nginx`)

* **Motivação:** Ataques de camada de aplicação (L7) como **HTTP Flood** e **Slowloris** podem usar conexões TCP totalmente legítimas. O *hardening* no Nginx garante que clientes que enviam cabeçalhos devagar sejam desconectados rapidamente e que IPs que disparam requisições em excesso sejam limitados (retornando `HTTP 429` ou `503`), preservando os recursos do servidor para o usuário legítimo.
* **O que deve ser feito:**
  1. Escrever `alvo/nginx/hardened.conf` aplicando as boas práticas de mitigação L7:
     * Capacidade adequada de conexões: `worker_connections 1024;` (ou superior).
     * *Timeouts* curtos contra Slowloris: `client_header_timeout 5s;`, `client_body_timeout 5s;`, `send_timeout 5s;`, `keepalive_timeout 10s;`.
     * Limite de conexões por IP: `limit_conn_zone $binary_remote_addr zone=addr:10m;` e `limit_conn addr 10;`.
     * Limite de requisições por segundo contra HTTP Flood: `limit_req_zone $binary_remote_addr zone=req_limit:10m rate=10r/s;` e `limit_req zone=req_limit burst=20 nodelay;` com `limit_req_status 429;`.
* **Mudanças nos arquivos de automação:**
  * `alvo/scripts/set_defenses.sh`: adicionar a flag `--hardening` (e o atalho `--all` combinando `--firewall --kernel --hardening`). Alterna o *symlink* `/etc/nginx/nginx.conf` entre `vulnerable.conf` e `hardened.conf` e executa restart completo do serviço.
* **Critério de validação:** Testar `--hardening` isoladamente contra Slowloris e HTTP Flood, verificando que o `monitor` continua recebendo `HTTP 200` com baixa latência enquanto o `atacante` passa a receber desconexões ou `HTTP 429`.

---

### Etapa 7 — Automação Final no Host e Consolidação dos Resultados

* **Motivação:** Com todas as peças validadas individualmente, a automação no host permite rodar toda a matriz de testes (todos os ataques × todos os cenários) com um único comando, garantindo intervalos de *cooldown* iguais, limpeza rigorosa de estado entre rodadas e reprodutibilidade total para demonstração ao professor.
* **O que deve ser feito:**
  1. Implementar `run_experiments.sh` na raiz do projeto, capaz de:
     * Aceitar filtros opcionais (ex.: `./run_experiments.sh all` ou `./run_experiments.sh slowloris`) para facilitar reexecuções rápidas, mas rodando **todos os ataques e todos os cenários** por padrão.
     * Iterar pelos 3 ataques (`syn_flood`, `slowloris`, `http_flood`) e pelos **6 cenários na ordem definida abaixo**.
     * Em cada iteração:
       1. Configurar defesas no alvo: `docker exec alvo /scripts/set_defenses.sh <FLAGS>`.
       2. Resetar estado: `docker exec alvo /scripts/reset_state.sh`.
       3. Iniciar coleta de recursos no host (`collect_resources.sh`) e coleta HTTP no monitor (`collect_metrics.sh`) em paralelo.
       4. Aguardar 5 segundos (fase pré-ataque) e disparar o script de ataque no container `atacante` por `D` segundos (ex.: 45s).
       5. Aguardar o término das coletas, garantir que nenhum processo de ataque ficou ativo (`pkill`) e esperar 5–10 segundos de *cooldown* antes da próxima iteração.
  2. Implementar `scripts_host/analyze_results.py` para ler todos os arquivos em `results/`, calcular automaticamente Disponibilidade (%), Latência Média/p95, Pico de CPU/RAM e Pico de `SYN_RECV`, e gerar os gráficos comparativos para o relatório.

---

## 4. Matriz de Cenários da Automação

A ordem abaixo segue exatamente a estratégia de avaliação: primeiro o **baseline**, depois cada defesa **isolada (uma a uma)**, seguido das combinações **incrementais** começando pelas duas camadas mais externas (**Firewall + Kernel**) até a pilha completa (**Defesa em Profundidade**).

| Ordem | Nome do Cenário | Flags passadas ao `set_defenses.sh` | Camadas Ativas | Objetivo Analítico |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `baseline` | `--none` | Nenhuma | Referência de falha sem proteção. |
| 2 | `only_firewall` | `--firewall` | Firewall (`nftables`) | Medir ganho isolado da filtragem L3/L4 na borda. |
| 3 | `only_kernel` | `--kernel` | Kernel (`sysctl`) | Medir ganho isolado dos *SYN Cookies* e tuning TCP. |
| 4 | `only_hardening` | `--hardening` | Nginx Hardening | Medir ganho isolado das proteções L7 no servidor web. |
| 5 | `inc_firewall_kernel` | `--firewall --kernel` | Firewall + Kernel | **1º Incremental:** duas camadas mais externas (borda + pilha TCP/IP). |
| 6 | `full_defense` | `--all` (`--firewall --kernel --hardening`) | Firewall + Kernel + Nginx | **Incremental Completo:** defesa em profundidade (L3/L4 + L7). |

### Resultado Esperado por Vetor (Guia de Sanidade para o Grupo)

Use esta tabela para conferir se os números coletados fazem sentido durante os testes:

| Ataque | `baseline` | `only_firewall` | `only_kernel` | `only_hardening` | `inc_firewall_kernel` | `full_defense` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **SYN Flood (`hping3`)** | Queda severa | Melhora parcial/alta | Alta proteção | Queda severa (L7 não vê SYN) | Alta proteção | Alta proteção |
| **Slowloris (`slowhttptest`)** | Queda severa | Alta proteção (`ct count`) | Queda severa | Alta proteção (`timeouts` / `limit_conn`) | Alta proteção | Proteção máxima |
| **HTTP Flood (`wrk`)** | Degradação / queda | Parcial (`ct count` ajuda pouco com poucas conexões keep-alive) | Degradação / queda | Alta proteção (`limit_req` -> 429) | Parcial | Proteção máxima |

---

## 5. Checklist Rápido para o Grupo

- [ ] **Etapa 1:** Subir `alvo` com limites de CPU/RAM e confirmar `HTTP 200` com `vulnerable.conf`.
- [ ] **Etapa 2:** Subir `atacante` e validar individualmente `attack_syn.sh`, `attack_slowloris.sh` e `attack_http.sh`.
- [ ] **Etapa 3:** Subir `monitor`, rodar coleta no host e confirmar geração dos CSVs em `results/`.
- [ ] **Etapa 4:** Implementar `--kernel` no `set_defenses.sh` e validar melhora no SYN Flood.
- [ ] **Etapa 5:** Implementar `rules_on.nft`, flag `--firewall` e `conntrack -F` no `reset_state.sh`.
- [ ] **Etapa 6:** Implementar `hardened.conf` e flag `--hardening` / `--all` no `set_defenses.sh`.
- [ ] **Etapa 7:** Finalizar `run_experiments.sh`, executar os 18 testes (3 ataques × 6 cenários) e gerar os gráficos com `analyze_results.py`.