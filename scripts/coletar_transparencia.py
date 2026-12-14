#!/usr/bin/env python3
"""
Coletor oficial de Gastos de Gabinete da Câmara Municipal de Natal-RN.

Fontes 100% oficiais e públicas do site da CMNat (https://www.cmnat.rn.gov.br/):
1. Cota Parlamentar / Verbas Indenizatórias (2025 e 2026):
   - GET  https://www.cmnat.rn.gov.br/consulta/consultar_vereador/?mes_id=M&ano=Y
   - POST https://www.cmnat.rn.gov.br/consulta/verbas_geral
   Retorna nota fiscal por nota fiscal (data, fundamento legal, tipo de despesa,
   fornecedor, CNPJ/CPF, número da nota, valor da nota e valor ressarcido).

2. Diárias e Passagens (2025 e 2026 — planilhas oficiais XLSX):
   - https://www.cmnat.rn.gov.br/assets/site/transparencia/diarias/RELACAO_DIARAS_CMNAT_2025_TRANSPARENCIA_29102025.xlsx
   - https://www.cmnat.rn.gov.br/assets/site/transparencia/diarias/Relacao_Diarias_2026_CMNAT.xlsx

Nota: Folha nominal de salários e lista nominal de assessores por gabinete não estão
disponíveis via API aberta na CMNat (o servidor de remuneração 187.19.200.217:8080
não responde publicamente e o portal publica apenas tabelas genéricas por cargo em PDF).
"""

from __future__ import annotations

import argparse
import html as html_lib
import io
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "transparencia"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CMNAT_BASE = "https://www.cmnat.rn.gov.br"
DIARIAS_URLS = {
    2025: f"{CMNAT_BASE}/assets/site/transparencia/diarias/RELACAO_DIARAS_CMNAT_2025_TRANSPARENCIA_29102025.xlsx",
    2026: f"{CMNAT_BASE}/assets/site/transparencia/diarias/Relacao_Diarias_2026_CMNAT.xlsx",
}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "RadarNatal-TransparenciaCollector/1.0 (+dados-abertos-cmnat)",
    "X-Requested-With": "XMLHttpRequest",
}


def parse_brl(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("R$", "").replace("\xa0", "").replace(" ", "")
    if not s or s == "-":
        return 0.0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def fetch_bytes(url: str, data: bytes | None = None, timeout: int = 25, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                return r.read()
        except Exception as exc:
            last_err = exc
            time.sleep(0.8 * attempt)
    raise RuntimeError(f"Falha ao acessar {url}: {last_err}")


def save_json(filename: str, data: Any) -> None:
    path = OUT_DIR / filename
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    size_kb = path.stat().st_size / 1024
    cnt = len(data) if isinstance(data, (list, dict)) else 1
    print(f"[OK] {filename:36s} | registros={cnt:6d} | {size_kb:8.1f} KB", flush=True)


def strip_tags(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    txt = html_lib.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def parse_verbas_html(body: str) -> list[dict[str, Any]]:
    """Extrai linhas de nota fiscal da tabela HTML retornada por /consulta/verbas_geral."""
    tables = re.findall(r"<table[^>]*>(.*?)</table>", body, re.S | re.I)
    if not tables:
        return []
    rows_out: list[dict[str, Any]] = []
    for tbl in tables:
        trs = re.findall(r"<tr[^>]*>(.*?)</tr>", tbl, re.S | re.I)
        for tr in trs:
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
            if len(tds) < 7:
                continue
            vals = [strip_tags(td) for td in tds]
            # Ignora linha de cabeçalho ou linha TOTAL
            first_up = vals[0].upper()
            if not vals[0] or first_up.startswith("TOTAL") or first_up == "DATA":
                continue
            # Formato padrão: Data | Fundamento Legal | Tipo de Despesa | Fornecedor | CNPJ/CPF | Num Nota | Valor Nota | Valor Ressarcido
            if len(vals) >= 8:
                data_str, fundamento, tipo, fornecedor, cnpj_cpf, num_nota, v_nota, v_ress = vals[:8]
            else:
                data_str, fundamento, tipo, fornecedor, cnpj_cpf, num_nota, v_nota = vals[:7]
                v_ress = v_nota
            if "TOTAL" in tipo.upper() or "TOTAL" in fornecedor.upper():
                continue
            valor_nota = round(parse_brl(v_nota), 2)
            valor_ressarcido = round(parse_brl(v_ress), 2)
            if valor_nota == 0 and valor_ressarcido == 0:
                continue
            # Converte DD/MM/YYYY -> YYYY-MM-DD se possível
            data_iso = data_str
            m_dt = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", data_str)
            if m_dt:
                data_iso = f"{m_dt.group(3)}-{m_dt.group(2)}-{m_dt.group(1)}"
            rows_out.append(
                {
                    "data": data_iso,
                    "fundamento_legal": fundamento,
                    "tipo_despesa": tipo,
                    "fornecedor": fornecedor,
                    "cnpj_cpf": cnpj_cpf,
                    "numero_nota": num_nota,
                    "valor_nota": valor_nota,
                    "valor_ressarcido": valor_ressarcido,
                }
            )
    return rows_out


def coletar_verbas_ano(ano: int) -> list[dict[str, Any]]:
    """Coleta todas as notas de Verba Indenizatória / Cota Parlamentar para um ano."""
    print(f"  [Verbas {ano}] Consultando meses disponíveis na CMNat...", flush=True)
    jobs: list[tuple[int, str, str]] = []
    for mes in range(1, 13):
        url = f"{CMNAT_BASE}/consulta/consultar_vereador/?mes_id={mes}&ano={ano}"
        try:
            raw = fetch_bytes(url, timeout=15)
            d = json.loads(raw.decode("utf-8", errors="ignore"))
        except Exception as exc:
            print(f"    Aviso {ano}-{mes:02d}: {exc}", flush=True)
            continue
        if not d.get("status"):
            continue
        for v in d.get("despesas", []):
            vid = str(v.get("id") or "").strip()
            vnom = str(v.get("nome") or "").strip()
            if vid and vnom:
                jobs.append((mes, vid, vnom))

    print(f"  [Verbas {ano}] {len(jobs)} relatórios mensais de vereadores para baixar...", flush=True)
    all_items: list[dict[str, Any]] = []

    def _fetch_one(job: tuple[int, str, str]) -> list[dict[str, Any]]:
        mes, vid, vnom = job
        payload = urllib.parse.urlencode(
            {
                "control": "consultar_vereador",
                "ano": str(ano),
                "mes_id": str(mes),
                "vereador_id": vid,
                "vereador_nome": vnom,
            }
        ).encode("utf-8")
        body = fetch_bytes(f"{CMNAT_BASE}/consulta/verbas_geral", data=payload, timeout=20).decode(
            "utf-8", errors="ignore"
        )
        itens = parse_verbas_html(body)
        for it in itens:
            it["ano"] = ano
            it["mes"] = mes
            it["cmnat_vereador_id"] = vid
            it["vereador_nome"] = vnom
        return itens

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_fetch_one, job) for job in jobs]
        done = 0
        for fut in as_completed(futs):
            done += 1
            try:
                all_items.extend(fut.result())
            except Exception as exc:
                print(f"    Aviso item verba {ano}: {exc}", flush=True)
            if done % 80 == 0 or done == len(jobs):
                print(f"    [Verbas {ano}] {done}/{len(jobs)} relatórios processados ({len(all_items)} notas)...", flush=True)

    all_items.sort(key=lambda x: (x["ano"], x["mes"], x["vereador_nome"], x.get("data", "")))
    return all_items


def parse_xlsx_rows(raw_bytes: bytes) -> list[list[str]]:
    """Leitor leve de XLSX em Python puro (sem openpyxl)."""
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root_ss = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root_ss.findall("s:si", ns):
                texts = [t.text or "" for t in si.findall(".//s:t", ns)]
                shared.append("".join(texts))

        sheets = [n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")]
        if not sheets:
            return []
        sheets.sort()
        root_sh = ET.fromstring(zf.read(sheets[0]))

        def col_index(cell_ref: str) -> int:
            letters = "".join(c for c in cell_ref if c.isalpha())
            idx = 0
            for ch in letters:
                idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
            return max(0, idx - 1)

        out: list[list[str]] = []
        for row_el in root_sh.findall(".//s:sheetData/s:row", ns):
            row_vals: list[str] = []
            for c_el in row_el.findall("s:c", ns):
                ref = c_el.attrib.get("r", "")
                idx = col_index(ref) if ref else len(row_vals)
                while len(row_vals) <= idx:
                    row_vals.append("")
                ctype = c_el.attrib.get("t", "")
                v_el = c_el.find("s:v", ns)
                val = ""
                if ctype == "s" and v_el is not None and v_el.text:
                    si = int(v_el.text)
                    val = shared[si] if 0 <= si < len(shared) else ""
                elif ctype == "inlineStr":
                    val = "".join(t.text or "" for t in c_el.findall(".//s:t", ns))
                elif v_el is not None and v_el.text:
                    val = v_el.text
                row_vals[idx] = val.strip()
            if any(v for v in row_vals):
                out.append(row_vals)
        return out


def excel_serial_to_iso(val: str) -> str:
    s = val.strip()
    if re.match(r"^\d{2}/\d{2}/\d{4}$", s):
        d, m, y = s.split("/")
        return f"{y}-{m}-{d}"
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    try:
        num = float(s)
        if 40000 <= num <= 60000:
            # Excel epoch 1899-12-30
            from datetime import timedelta

            dt = datetime(1899, 12, 30) + timedelta(days=int(num))
            return dt.strftime("%Y-%m-%d")
    except ValueError:
        pass
    return s


def coletar_diarias_ano(ano: int) -> list[dict[str, Any]]:
    url = DIARIAS_URLS.get(ano)
    if not url:
        return []
    print(f"  [Diárias {ano}] Baixando planilha oficial XLSX...", flush=True)
    try:
        raw = fetch_bytes(url, timeout=25)
    except Exception as exc:
        print(f"  [Diárias {ano}] Aviso: não foi possível baixar ({exc})", flush=True)
        return []

    try:
        rows = parse_xlsx_rows(raw)
    except Exception as exc:
        print(f"  [Diárias {ano}] Aviso: arquivo não é XLSX válido ({exc})", flush=True)
        return []
    if not rows:
        return []

    # Localiza linha de cabeçalho
    hdr_idx = -1
    headers: list[str] = []
    for i, r in enumerate(rows[:15]):
        joined = " ".join(r).lower()
        if ("benefici" in joined or "favorecid" in joined or "servidor" in joined or "nome" in joined) and (
            "valor" in joined or "destino" in joined or "diaria" in joined or "diária" in joined
        ):
            hdr_idx = i
            headers = [c.lower() for c in r]
            break

    if hdr_idx == -1:
        return []

    def find_col(*keys: str) -> int:
        for idx, h in enumerate(headers):
            if any(k in h for k in keys):
                return idx
        return -1

    c_nome = find_col("benefici", "favorecid", "servidor", "vereador", "nome")
    c_cargo = find_col("cargo", "função", "funcao", "lotação", "lotacao")
    c_destino = find_col("destino", "local", "cidade")
    c_motivo = find_col("motivo", "finalidade", "objetivo", "evento", "descri")
    c_inicio = find_col("início", "inicio", "saída", "saida", "período", "periodo", "data")
    c_fim = find_col("fim", "retorno", "chegada")
    c_qtd = find_col("qtd", "quant", "diárias", "diarias")
    c_valor = find_col("valor total", "total", "valor")

    out: list[dict[str, Any]] = []
    for r in rows[hdr_idx + 1 :]:
        def get_c(idx: int) -> str:
            return r[idx].strip() if 0 <= idx < len(r) else ""

        nome = get_c(c_nome)
        if not nome or nome.upper().startswith("TOTAL"):
            continue
        valor = round(parse_brl(get_c(c_valor)), 2)
        if valor <= 0:
            continue
        data_ini = excel_serial_to_iso(get_c(c_inicio)) if c_inicio >= 0 else ""
        data_fim = excel_serial_to_iso(get_c(c_fim)) if c_fim >= 0 else ""
        mes = 0
        m_ym = re.search(r"20\d{2}-(\d{2})", data_ini)
        if m_ym:
            mes = int(m_ym.group(1))
        out.append(
            {
                "ano": ano,
                "mes": mes,
                "nome": nome,
                "cargo": get_c(c_cargo),
                "destino": get_c(c_destino),
                "motivo": get_c(c_motivo),
                "data_inicio": data_ini or None,
                "data_fim": data_fim or None,
                "quantidade": get_c(c_qtd),
                "valor_total": valor,
            }
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    args = parser.parse_args()

    t0 = time.time()
    print(f"=== Coleta Transparência Câmara Municipal de Natal (modo: {args.mode}) ===", flush=True)

    counts: dict[str, int] = {}
    for ano in (2025, 2026):
        fname = f"verbas_{ano}.json"
        if args.mode == "incremental" and ano == 2025 and (OUT_DIR / fname).exists():
            existing = json.loads((OUT_DIR / fname).read_text(encoding="utf-8"))
            counts[f"verbas_{ano}"] = len(existing)
            print(f"[SKIP] {fname} mantido do cache ({len(existing)} notas)", flush=True)
        else:
            itens = coletar_verbas_ano(ano)
            save_json(fname, itens)
            counts[f"verbas_{ano}"] = len(itens)

        dfname = f"diarias_{ano}.json"
        if args.mode == "incremental" and ano == 2025 and (OUT_DIR / dfname).exists():
            existing_d = json.loads((OUT_DIR / dfname).read_text(encoding="utf-8"))
            counts[f"diarias_{ano}"] = len(existing_d)
            print(f"[SKIP] {dfname} mantido do cache ({len(existing_d)} registros)", flush=True)
        else:
            diarias = coletar_diarias_ano(ano)
            save_json(dfname, diarias)
            counts[f"diarias_{ano}"] = len(diarias)

    meta = {
        "coletado_em": datetime.now(timezone.utc).isoformat(),
        "duracao_segundos": round(time.time() - t0, 1),
        "fontes": {
            "verbas_2025": f"{CMNAT_BASE}/verbas-2025",
            "verbas_2026": f"{CMNAT_BASE}/verbas-2026",
            "diarias_2025": DIARIAS_URLS[2025],
            "diarias_2026": DIARIAS_URLS[2026],
            "portal_transparencia": f"{CMNAT_BASE}/portal-da-transparencia",
        },
        "nota_folha": (
            "A Câmara Municipal de Natal publica a Cota Parlamentar (Verba Indenizatória) nota por nota e "
            "planilhas de Diárias e Passagens em seu site oficial. A folha nominal de salários e a lista nominal "
            "de assessores por gabinete não estão disponíveis em API aberta."
        ),
        "contagens": counts,
    }
    save_json("coleta_transparencia_meta.json", meta)
    print(f"Coleta Transparência CMNat concluída em {meta['duracao_segundos']}s: {counts}", flush=True)


if __name__ == "__main__":
    main()
