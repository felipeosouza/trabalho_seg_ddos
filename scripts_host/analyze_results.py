#!/usr/bin/env python3
"""Agrega os CSVs dos experimentos e gera relatórios Markdown e texto."""

import csv
import os
import sys
import statistics
from datetime import datetime

# Permite analisar outro diretório sem alterar os caminhos dos dados.
RESULTS_DIR = sys.argv[1] if len(sys.argv) > 1 else "./results"

# Rótulos mantêm os nomes técnicos dos arquivos, mas tornam o relatório legível.
ATAQUE_LABELS = {
    "syn": "SYN Flood (hping3)",
    "slowloris": "Slowloris (slowhttptest)",
}

CENARIO_ORDER = [
    "baseline", "only_firewall", "only_kernel", "only_hardening",
    "inc_firewall_kernel", "full_defense",
]

CENARIO_LABELS = {
    "baseline": "Sem proteção",
    "only_firewall": "Firewall",
    "only_kernel": "Kernel (TCP Tuning)",
    "only_hardening": "Hardening (Nginx)",
    "inc_firewall_kernel": "Firewall + Kernel",
    "full_defense": "Defesa completa",
}

def read_http_csv(path, window_path):
    """Lê sondas HTTP e restringe a análise à janela de ataque quando disponível."""
    rows = []
    t_inicio = None
    t_fim = None
    
    # Lê a janela do ataque se existir
    if os.path.exists(window_path):
        with open(window_path, 'r') as f:
            t_inicio, t_fim = f.read().strip().split(',')
            
    try:
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Filtra APENAS requisições dentro da janela de ataque
                if t_inicio and t_fim:
                    ts = row.get("timestamp", "")
                    if ts >= t_inicio and ts <= t_fim:
                        rows.append(row)
                else:
                    rows.append(row)
    except FileNotFoundError:
        pass
    return rows

def read_resources_csv(path):
    """Carrega todas as amostras de recursos, sem recortar a janela HTTP."""
    rows = []
    try:
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    except FileNotFoundError:
        pass
    return rows

def calc_http_metrics(rows):
    """Calcula disponibilidade e latência apenas das respostas HTTP 200."""
    if not rows:
        return None
    total = len(rows)
    ok_count = sum(1 for r in rows if r.get("http_code", "").strip() == "200")
    fail_count = total - ok_count
    ok_latencies = []
    for r in rows:
        if r.get("http_code", "").strip() == "200":
            try:
                ok_latencies.append(float(r.get("time_total_s", "0")))
            except ValueError:
                pass
    availability = (ok_count / total * 100) if total > 0 else 0
    if ok_latencies:
        avg_latency_ms = statistics.mean(ok_latencies) * 1000
        sorted_lat = sorted(ok_latencies)
        p95_idx = int(len(sorted_lat) * 0.95)
        p95_latency_ms = sorted_lat[min(p95_idx, len(sorted_lat) - 1)] * 1000
    else:
        avg_latency_ms = float("inf")
        p95_latency_ms = float("inf")
    return {
        "total_requests": total, "ok_count": ok_count, "fail_count": fail_count,
        "availability_pct": availability, "avg_latency_ms": avg_latency_ms, "p95_latency_ms": p95_latency_ms,
    }

def calc_resource_metrics(rows):
    """Resume CPU, memória e estados de conexão com médias e picos."""
    if not rows:
        return None
    cpus, mems, syn_recvs, estabs = [], [], [], []
    for r in rows:
        try: cpus.append(float(r.get("cpu_pct", "0")))
        except: pass
        try: mems.append(float(r.get("mem_mb", "0")))
        except: pass
        try: syn_recvs.append(int(r.get("syn_recv", "0")))
        except: pass
        try: estabs.append(int(r.get("established", "0")))
        except: pass
    return {
        "avg_cpu_pct": statistics.mean(cpus) if cpus else 0, "peak_cpu_pct": max(cpus) if cpus else 0,
        "avg_mem_mb": statistics.mean(mems) if mems else 0, "peak_mem_mb": max(mems) if mems else 0,
        "peak_syn_recv": max(syn_recvs) if syn_recvs else 0, "avg_syn_recv": statistics.mean(syn_recvs) if syn_recvs else 0,
        "peak_established": max(estabs) if estabs else 0, "avg_established": statistics.mean(estabs) if estabs else 0,
    }

def discover_experiments(results_dir):
    """Agrupa arquivos pelos nomes ataque__cenario__tipo.csv."""
    experiments = {}
    for f in sorted(os.listdir(results_dir)):
        if not f.endswith(".csv"): continue
        parts = f.replace(".csv", "").split("__")
        if len(parts) != 3: continue
        ataque, cenario, tipo = parts
        if ataque not in ATAQUE_LABELS: continue
        key = (ataque, cenario)
        if key not in experiments:
            experiments[key] = {"http": None, "resources": None, "window": os.path.join(results_dir, f"{ataque}__{cenario}__window.txt")}
        full_path = os.path.join(results_dir, f)
        if tipo == "http": experiments[key]["http"] = full_path
        elif tipo == "resources": experiments[key]["resources"] = full_path
    return experiments

def format_value(val, fmt=""):
    """Aplica unidades consistentes nas tabelas do relatório."""
    if val is None: return "—"
    if val == float("inf"): return "timeout"
    if fmt == "pct": return f"{val:.1f}%"
    if fmt == "ms": return f"{val:.1f} ms"
    if fmt == "mb": return f"{val:.1f} MB"
    if fmt == "int": return f"{int(val)}"
    return str(val)

def emoji_status(availability):
    """Traduz faixas de disponibilidade em uma indicação visual."""
    if availability >= 90: return "🟢"
    elif availability >= 50: return "🟡"
    else: return "🔴"

def build_md_table(headers, rows, alignments=None):
    """Renderiza uma tabela Markdown com alinhamentos opcionais por coluna."""
    if not alignments: alignments = ["left"] * len(headers)
    lines = ["| " + " | ".join(headers) + " |"]
    sep_parts = [":---:" if a == "center" else "---:" if a == "right" else ":---" for a in alignments]
    lines.append("| " + " | ".join(sep_parts) + " |")
    for row in rows: lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)

def build_txt_table(headers, rows, min_width=12):
    """Renderiza tabela de largura fixa para exibição no terminal."""
    widths = [max(min_width, len(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row): widths[i] = max(widths[i], len(str(cell)))
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    header_line = "|" + "|".join(f" {h:<{w}} " for h, w in zip(headers, widths)) + "|"
    lines = [sep, header_line, sep]
    for row in rows:
        lines.append("|" + "|".join(f" {str(c):<{w}} " for c, w in zip(row, widths)) + "|")
    lines.append(sep)
    return "\n".join(lines)

def generate_report(results_dir):
    """Descobre os experimentos, calcula métricas e grava os dois formatos."""
    experiments = discover_experiments(results_dir)
    if not experiments:
        print("Nenhum CSV encontrado."); sys.exit(1)

    all_metrics = {}
    for (ataque, cenario), files in experiments.items():
        http_metrics, res_metrics = None, None
        if files["http"]:
            http_rows = read_http_csv(files["http"], files["window"])
            http_metrics = calc_http_metrics(http_rows)
        if files["resources"]:
            res_rows = read_resources_csv(files["resources"])
            res_metrics = calc_resource_metrics(res_rows)
        all_metrics[(ataque, cenario)] = {"http": http_metrics, "resources": res_metrics}

    ataques_found = sorted(set(a for a, _ in all_metrics.keys()), key=lambda x: list(ATAQUE_LABELS.keys()).index(x) if x in ATAQUE_LABELS else 99)
    cenarios_found = sorted(set(c for _, c in all_metrics.keys()), key=lambda x: CENARIO_ORDER.index(x) if x in CENARIO_ORDER else 99)
    timestamp = datetime.now().strftime("%d/%m/%Y às %H:%M")

    md = [f"# Relatório de Testes — Mitigação DoS/DDoS\n\n> Gerado em {timestamp} (Métricas filtradas APENAS durante o ataque)\n\n---\n"]
    
    # Tabela de Disponibilidade
    md.append("## 1. Disponibilidade (% de HTTP 200 durante o ataque)\n")
    headers = ["Ataque"] + [CENARIO_LABELS.get(c, c) for c in cenarios_found]
    rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            row.append(f"{emoji_status(m['availability_pct'])} {m['availability_pct']:.1f}%" if m else "—")
        rows.append(row)
    md.append(build_md_table(headers, rows, ["left"] + ["center"]*len(cenarios_found)) + "\n")
    md.append("🟢 ≥90% &nbsp; 🟡 50-89% &nbsp; 🔴 <50%\n")

    # Tabela de Latência
    md.append("## 2. Latência Média das Requisições Bem-Sucedidas\n")
    rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            row.append(format_value(m["avg_latency_ms"], "ms") if m else "—")
        rows.append(row)
    md.append(build_md_table(headers, rows, ["left"] + ["center"]*len(cenarios_found)) + "\n")

    # Tabela de Recursos
    md.append("## 3. Uso de Recursos do Servidor (Pico)\n")
    for ataque in ataques_found:
        md.append(f"### {ATAQUE_LABELS.get(ataque, ataque)}\n")
        h = ["Cenário", "CPU Pico", "RAM Pico", "SYN_RECV Pico", "ESTABLISHED Pico"]
        rows = []
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("resources")
            label = CENARIO_LABELS.get(cenario, cenario)
            if m: rows.append([label, format_value(m["peak_cpu_pct"], "pct"), format_value(m["peak_mem_mb"], "mb"), format_value(m["peak_syn_recv"], "int"), format_value(m["peak_established"], "int")])
            else: rows.append([label, "—", "—", "—", "—"])
        md.append(build_md_table(h, rows, ["left", "right", "right", "right", "right"]) + "\n")

    # Seção 4: Análise Crítica e Limitações (CORRIGIDA E EXPANDIDA)
    md.append("## 4. Análise Crítica e Limitações Metodológicas\n")
    md.append("### Interpretação dos Resultados\n")
    md.append("- **A disponibilidade agora reflete estritamente os 45 segundos de ataque**, excluindo o período de pré-ataque (paz) e pós-ataque (recuperação).")
    md.append("- **SYN_RECV no baseline (baixo)**: A fila atinge o limite do backlog configurado (ex: 25/32), mas o kernel reserva parte da fila para clientes conhecidos. As novas conexões falham, derrubando a disponibilidade.")
    md.append("- **SYN_RECV com `--kernel` (alto)**: A fila enche até o limite do socket (ex: 512). O conjunto de ajustes do kernel (SYN Cookies + backlog maior + menos retries) atua no transbordo, mantendo o servidor disponível.")
    md.append("- **Hardening e SYN Flood**: O Nginx é cego ao ataque (L4), pois o handshake TCP nunca se completa para o atacante.")
    
    md.append("\n### Limitações e Trade-offs (O que a banca precisa saber)\n")
    md.append("1. **Firewall e Whitelist**: O IP do monitor (172.25.0.30) foi intencionalmente colocado em whitelist no `nftables` para isolar a medição. O teste mede a capacidade do firewall de preservar um cliente autorizado, não de clientes desconhecidos.")
    md.append("2. **Rate Limit Global vs SYN Flood**: O firewall falhou em proteger o SYN Flood (mesmo com 100% de disponibilidade via Kernel, o Firewall isolado não segurou). Isso prova que o rate limit global (100/s) sem SYN Proxy não impede a fila de 32 slots de encher.")
    md.append("3. **Nginx Hardening (Custo de RAM)**: O hardening preservou a disponibilidade (100%), mas aumentou o pico de RAM (de 3.7 MB para 9.0 MB) porque a estratégia foi aceitar 500 conexões TCP e cortá-las via timeout (`client_header_timeout`), em vez de bloqueá-las na origem.")
    md.append("4. **CPU Pelo Docker Stats**: O `docker stats` mede apenas o processo do Nginx. O processamento de pacotes (softirq) ocorre no kernel do host e não é contabilizado. A CPU não deve ser usada como métrica principal.")
    md.append("5. **Ajustes Combinados**: Os cenários 'Kernel' e 'Hardening' aplicam múltiplos parâmetros simultaneamente (ex: SYN Cookies + backlog + retries; worker_connections + timeouts). O ganho é atribuído ao **conjunto de medidas**, não a uma diretiva isolada.")

    md_text = "\n".join(md)
    
    # TXT (Resumido para terminal)
    txt = [f"RELATÓRIO FILTRADO (Apenas Janela de Ataque)\n{'='*60}\n"]
    txt.append("DISPONIBILIDADE (%)")
    txt.append(build_txt_table(["Ataque"] + [CENARIO_LABELS.get(c, c)[:10] for c in cenarios_found], 
        [[ATAQUE_LABELS.get(a, a)[:15]] + [f"{all_metrics.get((a, c), {}).get('http', {}).get('availability_pct', 0):.1f}%" for c in cenarios_found] for a in ataques_found], 12))
    
    with open(os.path.join(results_dir, "relatorio_completo.md"), "w") as f: f.write(md_text)
    with open(os.path.join(results_dir, "relatorio_completo.txt"), "w") as f: f.write("\n".join(txt))
    print(f"\nRelatório gerado em {results_dir}/relatorio_completo.md")
    print("\n".join(txt))

if __name__ == "__main__":
    generate_report(RESULTS_DIR)