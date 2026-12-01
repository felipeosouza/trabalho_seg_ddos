#!/usr/bin/env python3
"""
analyze_results.py — Consolida os CSVs de experimentos e gera relatório
com tabelas comparativas prontas para colar no relatório do trabalho.

Uso:
    python3 scripts_host/analyze_results.py [results/]

Saída (em results/):
    relatorio_completo.md   — Relatório Markdown com todas as tabelas
    relatorio_completo.txt  — Mesma coisa em texto puro (para terminal)

Não requer dependências externas (só Python 3 stdlib).
"""
import csv
import os
import sys
import statistics
from collections import defaultdict
from datetime import datetime

# ─── Configuração ───────────────────────────────────────────────────
RESULTS_DIR = sys.argv[1] if len(sys.argv) > 1 else "./results"

ATAQUE_LABELS = {
    "syn": "SYN Flood (hping3)",
    "slowloris": "Slowloris (slowhttptest)",
}

CENARIO_ORDER = [
    "baseline",
    "only_firewall",
    "only_kernel",
    "only_hardening",
    "inc_firewall_kernel",
    "full_defense",
]

CENARIO_LABELS = {
    "baseline": "Sem proteção",
    "only_firewall": "Firewall",
    "only_kernel": "Kernel (SYN Cookies)",
    "only_hardening": "Hardening (Nginx)",
    "inc_firewall_kernel": "Firewall + Kernel",
    "full_defense": "Defesa completa",
}


# ─── Funções de leitura ────────────────────────────────────────────
def read_http_csv(path):
    """Lê CSV de métricas HTTP e retorna lista de dicts."""
    rows = []
    try:
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    except FileNotFoundError:
        pass
    return rows


def read_resources_csv(path):
    """Lê CSV de recursos e retorna lista de dicts."""
    rows = []
    try:
        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    except FileNotFoundError:
        pass
    return rows


# ─── Funções de cálculo ────────────────────────────────────────────
def calc_http_metrics(rows):
    """Calcula métricas a partir das linhas do CSV HTTP."""
    if not rows:
        return None

    total = len(rows)
    ok_count = sum(1 for r in rows if r.get("http_code", "").strip() == "200")
    fail_count = total - ok_count

    latencies = []
    for r in rows:
        try:
            t = float(r.get("time_total_s", "0"))
            latencies.append(t)
        except ValueError:
            pass

    ok_latencies = []
    for r in rows:
        if r.get("http_code", "").strip() == "200":
            try:
                t = float(r.get("time_total_s", "0"))
                ok_latencies.append(t)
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
        "total_requests": total,
        "ok_count": ok_count,
        "fail_count": fail_count,
        "availability_pct": availability,
        "avg_latency_ms": avg_latency_ms,
        "p95_latency_ms": p95_latency_ms,
    }


def calc_resource_metrics(rows):
    """Calcula métricas a partir das linhas do CSV de recursos."""
    if not rows:
        return None

    cpus = []
    mems = []
    syn_recvs = []
    estabs = []

    for r in rows:
        try:
            cpus.append(float(r.get("cpu_pct", "0")))
        except ValueError:
            pass
        try:
            mems.append(float(r.get("mem_mb", "0")))
        except ValueError:
            pass
        try:
            syn_recvs.append(int(r.get("syn_recv", "0")))
        except ValueError:
            pass
        try:
            estabs.append(int(r.get("established", "0")))
        except ValueError:
            pass

    return {
        "avg_cpu_pct": statistics.mean(cpus) if cpus else 0,
        "peak_cpu_pct": max(cpus) if cpus else 0,
        "avg_mem_mb": statistics.mean(mems) if mems else 0,
        "peak_mem_mb": max(mems) if mems else 0,
        "peak_syn_recv": max(syn_recvs) if syn_recvs else 0,
        "avg_syn_recv": statistics.mean(syn_recvs) if syn_recvs else 0,
        "peak_established": max(estabs) if estabs else 0,
        "avg_established": statistics.mean(estabs) if estabs else 0,
    }


# ─── Descoberta de arquivos ────────────────────────────────────────
def discover_experiments(results_dir):
    """Descobre pares de CSV no diretório de resultados."""
    experiments = {}

    for f in sorted(os.listdir(results_dir)):
        if not f.endswith(".csv"):
            continue
        # Padrão: <ataque>__<cenario>__<tipo>.csv
        parts = f.replace(".csv", "").split("__")
        if len(parts) != 3:
            continue

        ataque, cenario, tipo = parts
        if ataque not in ATAQUE_LABELS:
            continue
        key = (ataque, cenario)

        if key not in experiments:
            experiments[key] = {"http": None, "resources": None}

        full_path = os.path.join(results_dir, f)
        if tipo == "http":
            experiments[key]["http"] = full_path
        elif tipo == "resources":
            experiments[key]["resources"] = full_path

    return experiments


# ─── Formatação de tabelas ──────────────────────────────────────────
def format_value(val, fmt=""):
    """Formata um valor para exibição."""
    if val is None:
        return "—"
    if val == float("inf"):
        return "timeout"
    if fmt == "pct":
        return f"{val:.1f}%"
    if fmt == "ms":
        return f"{val:.1f} ms"
    if fmt == "mb":
        return f"{val:.1f} MB"
    if fmt == "int":
        return f"{int(val)}"
    return str(val)


def emoji_status(availability):
    """Retorna emoji baseado na disponibilidade."""
    if availability >= 90:
        return "🟢"
    elif availability >= 50:
        return "🟡"
    else:
        return "🔴"


def build_md_table(headers, rows, alignments=None):
    """Constrói tabela Markdown."""
    if not alignments:
        alignments = ["left"] * len(headers)

    lines = []
    lines.append("| " + " | ".join(headers) + " |")

    sep_parts = []
    for a in alignments:
        if a == "center":
            sep_parts.append(":---:")
        elif a == "right":
            sep_parts.append("---:")
        else:
            sep_parts.append(":---")
    lines.append("| " + " | ".join(sep_parts) + " |")

    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")

    return "\n".join(lines)


def build_txt_table(headers, rows, min_width=12):
    """Constrói tabela em texto puro com bordas."""
    # Calcula larguras
    widths = [max(min_width, len(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    header_line = "|" + "|".join(f" {h:<{w}} " for h, w in zip(headers, widths)) + "|"

    lines = [sep, header_line, sep]
    for row in rows:
        line = "|" + "|".join(
            f" {str(c):<{w}} " for c, w in zip(row, widths)
        ) + "|"
        lines.append(line)
    lines.append(sep)

    return "\n".join(lines)


# ─── Geração do relatório ──────────────────────────────────────────
def generate_report(results_dir):
    experiments = discover_experiments(results_dir)

    if not experiments:
        print(f"Nenhum CSV encontrado em {results_dir}/")
        print("Execute ./run_experiments.sh primeiro.")
        sys.exit(1)

    # Calcula métricas para cada experimento
    all_metrics = {}
    for (ataque, cenario), files in experiments.items():
        http_metrics = None
        res_metrics = None

        if files["http"]:
            http_rows = read_http_csv(files["http"])
            http_metrics = calc_http_metrics(http_rows)

        if files["resources"]:
            res_rows = read_resources_csv(files["resources"])
            res_metrics = calc_resource_metrics(res_rows)

        all_metrics[(ataque, cenario)] = {
            "http": http_metrics,
            "resources": res_metrics,
        }

    # Descobre quais ataques e cenários existem
    ataques_found = sorted(set(a for a, _ in all_metrics.keys()),
                           key=lambda x: list(ATAQUE_LABELS.keys()).index(x)
                           if x in ATAQUE_LABELS else 99)
    cenarios_found = sorted(set(c for _, c in all_metrics.keys()),
                            key=lambda x: CENARIO_ORDER.index(x)
                            if x in CENARIO_ORDER else 99)

    timestamp = datetime.now().strftime("%d/%m/%Y às %H:%M")

    # ─── Monta relatório Markdown ───────────────────────────────
    md = []
    md.append("# Relatório de Testes — Mitigação DoS/DDoS")
    md.append("")
    md.append(f"> Gerado automaticamente em {timestamp}")
    md.append("")
    md.append("---")
    md.append("")

    # Tabela resumo geral: Disponibilidade
    md.append("## 1. Disponibilidade (% de requisições HTTP 200)")
    md.append("")
    md.append("Esta tabela mostra a porcentagem de requisições do cliente "
              "legítimo que receberam resposta HTTP 200 durante o ataque.")
    md.append("")

    headers = ["Ataque"] + [CENARIO_LABELS.get(c, c) for c in cenarios_found]
    rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                val = m["availability_pct"]
                row.append(f"{emoji_status(val)} {val:.1f}%")
            else:
                row.append("—")
        rows.append(row)

    alignments = ["left"] + ["center"] * len(cenarios_found)
    md.append(build_md_table(headers, rows, alignments))
    md.append("")
    md.append("🟢 ≥90% &nbsp; 🟡 50-89% &nbsp; 🔴 <50%")
    md.append("")

    # Tabela: Latência média
    md.append("## 2. Latência Média das Requisições Bem-Sucedidas")
    md.append("")
    md.append("Tempo médio de resposta (em milissegundos) apenas das "
              "requisições que retornaram HTTP 200.")
    md.append("")

    rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                row.append(format_value(m["avg_latency_ms"], "ms"))
            else:
                row.append("—")
        rows.append(row)

    md.append(build_md_table(headers, rows, alignments))
    md.append("")

    # Tabela: Latência P95
    md.append("## 3. Latência P95 das Requisições Bem-Sucedidas")
    md.append("")
    md.append("Percentil 95 da latência — 95% das requisições bem-sucedidas "
              "ficaram abaixo deste valor.")
    md.append("")

    rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                row.append(format_value(m["p95_latency_ms"], "ms"))
            else:
                row.append("—")
        rows.append(row)

    md.append(build_md_table(headers, rows, alignments))
    md.append("")

    # Tabela: Uso de recursos
    md.append("## 4. Uso de Recursos do Servidor (Pico)")
    md.append("")
    md.append("Pico de CPU, RAM e conexões TCP no container alvo durante o ataque.")
    md.append("")

    for ataque in ataques_found:
        md.append(f"### {ATAQUE_LABELS.get(ataque, ataque)}")
        md.append("")

        h = ["Cenário", "CPU Pico", "CPU Média", "RAM Pico",
             "SYN_RECV Pico", "ESTABLISHED Pico"]
        a = ["left", "right", "right", "right", "right", "right"]
        rows = []

        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("resources")
            label = CENARIO_LABELS.get(cenario, cenario)
            if m:
                rows.append([
                    label,
                    format_value(m["peak_cpu_pct"], "pct"),
                    format_value(m["avg_cpu_pct"], "pct"),
                    format_value(m["peak_mem_mb"], "mb"),
                    format_value(m["peak_syn_recv"], "int"),
                    format_value(m["peak_established"], "int"),
                ])
            else:
                rows.append([label, "—", "—", "—", "—", "—"])

        md.append(build_md_table(h, rows, a))
        md.append("")

    # Seção de análise detalhada por ataque
    md.append("## 5. Análise Detalhada por Cenário")
    md.append("")

    for ataque in ataques_found:
        md.append(f"### {ATAQUE_LABELS.get(ataque, ataque)}")
        md.append("")

        h = ["Cenário", "Requisições", "✅ OK", "❌ Falha",
             "Disponib.", "Latência Média", "Latência P95"]
        a = ["left", "right", "right", "right", "right", "right", "right"]
        rows = []

        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            label = CENARIO_LABELS.get(cenario, cenario)
            if m:
                rows.append([
                    label,
                    format_value(m["total_requests"], "int"),
                    format_value(m["ok_count"], "int"),
                    format_value(m["fail_count"], "int"),
                    format_value(m["availability_pct"], "pct"),
                    format_value(m["avg_latency_ms"], "ms"),
                    format_value(m["p95_latency_ms"], "ms"),
                ])
            else:
                rows.append([label, "—", "—", "—", "—", "—", "—"])

        md.append(build_md_table(h, rows, a))
        md.append("")

    # Seção de ganho percentual
    md.append("## 6. Ganho de Disponibilidade vs Baseline")
    md.append("")
    md.append("Diferença em pontos percentuais de disponibilidade em relação "
              "ao cenário sem proteção.")
    md.append("")

    headers = ["Ataque"] + [CENARIO_LABELS.get(c, c)
                            for c in cenarios_found if c != "baseline"]
    rows = []
    for ataque in ataques_found:
        baseline_m = all_metrics.get((ataque, "baseline"), {}).get("http")
        baseline_avail = baseline_m["availability_pct"] if baseline_m else 0

        row = [ATAQUE_LABELS.get(ataque, ataque)]
        for cenario in cenarios_found:
            if cenario == "baseline":
                continue
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                delta = m["availability_pct"] - baseline_avail
                sign = "+" if delta >= 0 else ""
                row.append(f"{sign}{delta:.1f} pp")
            else:
                row.append("—")
        rows.append(row)

    alignments = ["left"] + ["center"] * (len(cenarios_found) - 1)
    md.append(build_md_table(headers, rows, alignments))
    md.append("")

    # Conclusão automática (CORRIGIDA AQUI)
    md.append("## 7. Interpretação dos Resultados")
    md.append("")
    md.append("### Como ler as tabelas")
    md.append("")
    md.append("- **Disponibilidade**: quanto mais perto de 100%, melhor "
              "a defesa protegeu o serviço.")
    md.append("- **Latência**: valores menores indicam que o servidor "
              "respondeu mais rápido mesmo sob ataque.")
    md.append("- **SYN_RECV no baseline (baixo)**: a fila atinge o limite "
              "do backlog configurado (ex: 25/32). O kernel reserva parte da "
              "fila para clientes conhecidos (proven peers), mas as novas "
              "conexões falham, derrubando a disponibilidade.")
    md.append("- **SYN_RECV com `--kernel` (alto)**: a fila enche até o limite "
              "do socket (ex: 512). No entanto, o SYN Cookies atua no transbordo, "
              "impedindo a alocação de memória pesada e mantendo o servidor "
              "disponível (100%).")
    md.append("- **ESTABLISHED alto no baseline do Slowloris**: confirma "
              "que conexões lentas ocuparam todos os workers do Nginx.")
    md.append("- **ESTABLISHED baixo com firewall/hardening**: confirma "
              "que o `ct count` ou `limit_conn` cortou conexões abusivas.")
    md.append("")

    md_text = "\n".join(md)

    # ─── Monta relatório TXT (texto puro) ──────────────────────
    txt = []
    txt.append("=" * 70)
    txt.append("  RELATÓRIO DE TESTES — MITIGAÇÃO DoS/DDoS")
    txt.append(f"  Gerado em {timestamp}")
    txt.append("=" * 70)
    txt.append("")

    txt.append("DISPONIBILIDADE (% de HTTP 200 durante o ataque)")
    txt.append("-" * 70)

    t_headers = ["Ataque"] + [CENARIO_LABELS.get(c, c)[:15]
                              for c in cenarios_found]
    t_rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)[:20]]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                row.append(f"{m['availability_pct']:.1f}%")
            else:
                row.append("—")
        t_rows.append(row)

    txt.append(build_txt_table(t_headers, t_rows, 15))
    txt.append("")

    txt.append("LATÊNCIA MÉDIA (ms) — Apenas requisições bem-sucedidas")
    txt.append("-" * 70)

    t_rows = []
    for ataque in ataques_found:
        row = [ATAQUE_LABELS.get(ataque, ataque)[:20]]
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("http")
            if m:
                row.append(format_value(m["avg_latency_ms"], "ms"))
            else:
                row.append("—")
        t_rows.append(row)

    txt.append(build_txt_table(t_headers, t_rows, 15))
    txt.append("")

    for ataque in ataques_found:
        txt.append(f"USO DE RECURSOS — {ATAQUE_LABELS.get(ataque, ataque)}")
        txt.append("-" * 70)

        t_h = ["Cenário", "CPU Pico", "RAM Pico", "SYN_RECV", "ESTAB"]
        t_rows = []
        for cenario in cenarios_found:
            m = all_metrics.get((ataque, cenario), {}).get("resources")
            label = CENARIO_LABELS.get(cenario, cenario)[:18]
            if m:
                t_rows.append([
                    label,
                    format_value(m["peak_cpu_pct"], "pct"),
                    format_value(m["peak_mem_mb"], "mb"),
                    format_value(m["peak_syn_recv"], "int"),
                    format_value(m["peak_established"], "int"),
                ])
            else:
                t_rows.append([label, "—", "—", "—", "—"])

        txt.append(build_txt_table(t_h, t_rows, 15))
        txt.append("")

    txt_text = "\n".join(txt)

    # ─── Salva arquivos ─────────────────────────────────────────
    md_path = os.path.join(results_dir, "relatorio_completo.md")
    txt_path = os.path.join(results_dir, "relatorio_completo.txt")

    with open(md_path, "w") as f:
        f.write(md_text)

    with open(txt_path, "w") as f:
        f.write(txt_text)

    print(f"\n{'=' * 60}")
    print(f"  Relatório gerado com sucesso!")
    print(f"{'=' * 60}")
    print(f"  Markdown: {md_path}")
    print(f"  Texto:    {txt_path}")
    print(f"  Testes analisados: {len(all_metrics)}")
    print(f"{'=' * 60}\n")

    # Exibe o relatório TXT no terminal
    print(txt_text)


# ─── Main ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    generate_report(RESULTS_DIR)