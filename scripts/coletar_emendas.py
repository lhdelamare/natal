#!/usr/bin/env python3
"""
Coletor oficial de Emendas Parlamentares recebidas por Natal-RN.

Fontes 100% públicas, oficiais e abertas (sem chave de API):
1. Portal da Transparência do Governo Federal (CGU):
   https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/emendas-parlamentares/EmendasParlamentares.zip
   - EmendasParlamentares_PorFavorecido.csv (repasses recebidos por Prefeitura, UFRN, hospitais, entidades em Natal/RN)
   - EmendasParlamentares.csv (metadados de função/subfunção/ação + emendas com localidade direta NATAL - RN / IBGE 2408102)
   - EmendasParlamentares_Parcerias.csv e PlanodeTrabalhoParcerias.csv (parcerias federais em Natal/RN)
   - EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv (detalhamento de objeto das Emendas Pix)
   - EmendasParlamentares_Convenios.csv (convênios em Natal/RN)

2. Transferegov.br — API Pública de Transferências Especiais (Emendas Pix):
   https://api.transferegov.gestao.gov.br/transferenciasespeciais/
   - plano_acao_especial (CNPJ 08241747000143 — Município de Natal)
   - empenho_especial, plano_trabalho_especial, executor_especial, meta_especial,
     relatorio_gestao_novo_especial e relatorio_gestao_especial
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "emendas"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CGU_ZIP_URL = (
    "https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/"
    "emendas-parlamentares/EmendasParlamentares.zip"
)
TRANSFEREGOV_BASE = "https://api.transferegov.gestao.gov.br/transferenciasespeciais"
NATAL_CNPJ = "08241747000143"
NATAL_IBGE = "2408102"
RN_TRANSPARENCIA_EMENDAS = "https://transparencia.rn.gov.br/emendas-estado"


def parse_brl(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("R$", "").replace(" ", "")
    if not s or s == "-":
        return 0.0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def fetch_json(url: str, timeout: int = 35, retries: int = 3) -> Any:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "RadarNatal/1.0 (+dados-abertos)", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"Falha ao baixar {url}: {last_err}")


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def coletar_cgu() -> dict[str, int]:
    """Baixa (ou reutiliza) o ZIP oficial da CGU e extrai apenas registros de Natal/RN."""
    local_zip = DATA_DIR / "EmendasParlamentares.zip"
    tmp_zip_path: Path | None = None

    if local_zip.exists() and local_zip.stat().st_size > 10_000_000:
        zip_path = local_zip
        print(f"  [CGU] Reutilizando {local_zip.name} já baixado ({local_zip.stat().st_size / 1e6:.1f} MB)...", flush=True)
    else:
        tmp_fd, tmp_name = tempfile.mkstemp(suffix=".zip", prefix="cgu_emendas_")
        os.close(tmp_fd)
        tmp_zip_path = Path(tmp_name)
        zip_path = tmp_zip_path
        print("  [CGU] Baixando EmendasParlamentares.zip do Portal da Transparência...", flush=True)
        req = urllib.request.Request(CGU_ZIP_URL, headers={"User-Agent": "RadarNatal/1.0"})
        with urllib.request.urlopen(req, timeout=240) as r:
            tmp_zip_path.write_bytes(r.read())
        print(f"  [CGU] Download concluído ({tmp_zip_path.stat().st_size / 1e6:.1f} MB)", flush=True)

    counts: dict[str, int] = {}
    try:
        with zipfile.ZipFile(zip_path) as zf:
            # 1. Indexar metadados de EmendasParlamentares.csv + extrair diretas de NATAL - RN
            emenda_meta: dict[str, dict[str, Any]] = {}
            diretas_natal: list[dict[str, Any]] = []
            with zf.open("EmendasParlamentares.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    cod = (r.get("Código da Emenda") or "").strip()
                    meta = {
                        "ano_emenda": (r.get("Ano da Emenda") or "").strip(),
                        "tipo": (r.get("Tipo de Emenda") or "").strip(),
                        "autor": (r.get("Nome do Autor da Emenda") or "").strip(),
                        "numero": (r.get("Número da emenda") or "").strip(),
                        "funcao": (r.get("Nome Função") or "").strip(),
                        "subfuncao": (r.get("Nome Subfunção") or "").strip(),
                        "programa": (r.get("Nome Programa") or "").strip(),
                        "acao": (r.get("Nome Ação") or "").strip(),
                        "localidade": (r.get("Localidade de aplicação do recurso") or "").strip(),
                    }
                    if cod and cod != "Sem informação" and cod not in emenda_meta:
                        emenda_meta[cod] = meta

                    ibge = (r.get("Código Município IBGE") or "").strip()
                    loc = meta["localidade"].upper()
                    if ibge == NATAL_IBGE or loc == "NATAL - RN":
                        diretas_natal.append(
                            {
                                "codigo": cod,
                                **meta,
                                "valor_empenhado": round(parse_brl(r.get("Valor Empenhado")), 2),
                                "valor_liquidado": round(parse_brl(r.get("Valor Liquidado")), 2),
                                "valor_pago": round(parse_brl(r.get("Valor Pago")), 2),
                                "valor_rp_inscrito": round(parse_brl(r.get("Valor Restos A Pagar Inscritos")), 2),
                                "valor_rp_pago": round(parse_brl(r.get("Valor Restos A Pagar Pagos")), 2),
                            }
                        )

            save_json(DATA_DIR / "cgu_emendas_diretas_natal.json", diretas_natal)
            counts["cgu_diretas"] = len(diretas_natal)

            # 2. PorFavorecido — todos os repasses federais recebidos por favorecidos em Natal/RN
            favorecidos: list[dict[str, Any]] = []
            with zf.open("EmendasParlamentares_PorFavorecido.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    uf = (r.get("UF Favorecido") or "").strip().upper()
                    mun = (r.get("Município Favorecido") or "").strip().upper()
                    if uf != "RN" or mun != "NATAL":
                        continue
                    cod = (r.get("Código da Emenda") or "").strip()
                    meta = emenda_meta.get(cod, {})
                    ano_mes = (r.get("Ano/Mês") or "").strip()
                    ano_rep = int(ano_mes[:4]) if len(ano_mes) >= 4 and ano_mes[:4].isdigit() else 0
                    mes_rep = int(ano_mes[4:6]) if len(ano_mes) >= 6 and ano_mes[4:6].isdigit() else 0
                    favorecidos.append(
                        {
                            "codigo_emenda": cod,
                            "ano_emenda": int(meta["ano_emenda"]) if meta.get("ano_emenda", "").isdigit() else ano_rep,
                            "ano_mes": ano_mes,
                            "ano": ano_rep,
                            "mes": mes_rep,
                            "autor": (r.get("Nome do Autor da Emenda") or meta.get("autor") or "Sem informação").strip(),
                            "tipo": (r.get("Tipo de Emenda") or meta.get("tipo") or "").strip(),
                            "funcao": meta.get("funcao") or "Não informada",
                            "subfuncao": meta.get("subfuncao") or "",
                            "acao": meta.get("acao") or "",
                            "favorecido_codigo": (r.get("Código do Favorecido") or "").strip(),
                            "favorecido": (r.get("Favorecido") or "").strip(),
                            "natureza_juridica": (r.get("Natureza Jurídica") or "").strip(),
                            "tipo_favorecido": (r.get("Tipo Favorecido") or "").strip(),
                            "valor_recebido": round(parse_brl(r.get("Valor Recebido")), 2),
                        }
                    )
            save_json(DATA_DIR / "cgu_favorecidos_natal.json", favorecidos)
            counts["cgu_favorecidos"] = len(favorecidos)

            # 3. Parcerias + metas do plano de trabalho
            metas_parceria: dict[str, list[dict[str, Any]]] = {}
            with zf.open("EmendasParlamentares_PlanodeTrabalhoParcerias.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    if (r.get("UF") or "").strip().upper() != "RN":
                        continue
                    if (r.get("Município") or "").strip().upper() != "NATAL":
                        continue
                    cp = (r.get("Código da Parceria") or "").strip()
                    metas_parceria.setdefault(cp, []).append(
                        {
                            "meta": (r.get("Meta") or "").strip(),
                            "etapa": (r.get("Etapa") or "").strip(),
                            "item": (r.get("Item") or "").strip(),
                            "valor": round(parse_brl(r.get("Valor do Item (R$)")), 2),
                        }
                    )

            parcerias: list[dict[str, Any]] = []
            with zf.open("EmendasParlamentares_Parcerias.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    if (r.get("UF") or "").strip().upper() != "RN":
                        continue
                    if (r.get("Município") or "").strip().upper() != "NATAL":
                        continue
                    cod_em = (r.get("Emenda Parlamentar") or "").strip()
                    cod_parc = (r.get("Código da Parceria") or "").strip()
                    meta = emenda_meta.get(cod_em, {})
                    ano_str = cod_em[:4] if len(cod_em) >= 4 and cod_em[:4].isdigit() else meta.get("ano_emenda", "")
                    parcerias.append(
                        {
                            "codigo_emenda": cod_em,
                            "ano": int(ano_str) if str(ano_str).isdigit() else 0,
                            "autor": (r.get("Autor da Emenda") or meta.get("autor") or "").strip(),
                            "codigo_parceria": cod_parc,
                            "situacao": (r.get("Situação da Parceria") or "").strip(),
                            "ente_repassador": (r.get("Ente Repassador") or "").strip(),
                            "beneficiario": (r.get("Beneficiário (Ente Recebedor)") or "").strip(),
                            "cnpj_beneficiario": (r.get("CNPJ Beneficiário (Ente Recebedor)") or "").strip(),
                            "objeto": (r.get("Objeto") or "").strip(),
                            "inicio_execucao": (r.get("Início Período Execução") or "").strip(),
                            "fim_execucao": (r.get("Fim Período Execução") or "").strip(),
                            "valor": round(parse_brl(r.get("Valor (R$)")), 2),
                            "funcao": meta.get("funcao") or "",
                            "itens_plano": metas_parceria.get(cod_parc, [])[:10],
                        }
                    )
            save_json(DATA_DIR / "cgu_parcerias_natal.json", parcerias)
            counts["cgu_parcerias"] = len(parcerias)

            # 4. Planos de trabalho de Transferências Especiais (Emendas Pix)
            planos_pix: list[dict[str, Any]] = []
            with zf.open("EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    uf = (r.get("UF do Beneficiário") or "").strip().upper()
                    cnpj = (r.get("CNPJ do Beneficiário") or "").strip()
                    ben = (r.get("Beneficiário") or "").strip().upper()
                    if uf != "RN":
                        continue
                    if cnpj != NATAL_CNPJ and "NATAL" not in ben:
                        continue
                    cod_em = (r.get("Emenda Parlamentar") or "").strip()
                    ano_str = cod_em[:4] if len(cod_em) >= 4 and cod_em[:4].isdigit() else ""
                    planos_pix.append(
                        {
                            "codigo_emenda": cod_em,
                            "ano": int(ano_str) if ano_str.isdigit() else 0,
                            "autor": (r.get("Autor da Emenda") or "").strip(),
                            "programa": (r.get("Programa do Plano de Trabalho") or "").strip(),
                            "situacao_plano_trabalho": (r.get("Situação do Plano de Trabalho") or "").strip(),
                            "cnpj_beneficiario": cnpj,
                            "beneficiario": (r.get("Beneficiário") or "").strip(),
                            "plano_acao": (r.get("Plano de Ação") or "").strip(),
                            "situacao_plano_acao": (r.get("Situação do Plano de Ação") or "").strip(),
                            "objeto": (r.get("Detalhamento do Objeto") or "").strip(),
                            "valor": round(parse_brl(r.get("Valor")), 2),
                        }
                    )
            save_json(DATA_DIR / "cgu_planos_pix_natal.json", planos_pix)
            counts["cgu_planos_pix"] = len(planos_pix)

            # 5. Convênios em NATAL - RN
            convenios: list[dict[str, Any]] = []
            with zf.open("EmendasParlamentares_Convenios.csv") as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"), delimiter=";")
                for r in reader:
                    loc = (r.get("Localidade do gasto") or "").strip().upper()
                    if loc != "NATAL - RN":
                        continue
                    cod_em = (r.get("Código da Emenda") or "").strip()
                    meta = emenda_meta.get(cod_em, {})
                    convenios.append(
                        {
                            "codigo_emenda": cod_em,
                            "autor": meta.get("autor") or "Sem informação",
                            "tipo": (r.get("Tipo de Emenda") or "").strip(),
                            "funcao": (r.get("Nome Função") or "").strip(),
                            "subfuncao": (r.get("Nome Subfunção") or "").strip(),
                            "data_publicacao": (r.get("Data Publicação Convênio") or "").strip(),
                            "convenente": (r.get("Convenente") or "").strip(),
                            "objeto": (r.get("Objeto Convênio") or "").strip(),
                            "numero_convenio": (r.get("Número Convênio") or "").strip(),
                            "valor": round(parse_brl(r.get("Valor Convênio")), 2),
                        }
                    )
            save_json(DATA_DIR / "cgu_convenios_natal.json", convenios)
            counts["cgu_convenios"] = len(convenios)
    finally:
        if tmp_zip_path and tmp_zip_path.exists():
            tmp_zip_path.unlink()
        if local_zip.exists():
            local_zip.unlink()

    return counts


def coletar_transferegov_pix() -> int:
    """Coleta planos de ação de Transferências Especiais (Emendas Pix), empenhos, metas e relatórios de gestão de Natal."""
    print("  [Transferegov] Buscando Transferências Especiais (Emendas Pix) de Natal...", flush=True)
    url = f"{TRANSFEREGOV_BASE}/plano_acao_especial?cnpj_beneficiario_plano_acao=eq.{NATAL_CNPJ}&limit=500"
    planos = fetch_json(url)
    if not isinstance(planos, list):
        planos = []

    pids = [str(p["id_plano_acao"]) for p in planos if p.get("id_plano_acao") is not None]

    empenhos_by_plano: dict[int, list[dict[str, Any]]] = {}
    pt_by_plano: dict[int, dict[str, Any]] = {}
    exec_by_plano: dict[int, list[dict[str, Any]]] = {}
    metas_by_exec: dict[int, list[dict[str, Any]]] = {}
    rel_novo_by_plano: dict[int, list[dict[str, Any]]] = {}
    rel_antigo_by_plano: dict[int, list[dict[str, Any]]] = {}

    try:
        emp_url = f"{TRANSFEREGOV_BASE}/empenho_especial?cnpj_beneficiario_empenho=eq.{NATAL_CNPJ}&limit=1000"
        empenhos = fetch_json(emp_url)
        if isinstance(empenhos, list):
            for e in empenhos:
                pid = e.get("id_plano_acao")
                if pid is not None:
                    empenhos_by_plano.setdefault(pid, []).append(e)
    except Exception as exc:
        print(f"  [Transferegov] Aviso ao buscar empenhos: {exc}", flush=True)

    # Pagina em lotes de 80 IDs para evitar URL muito longa
    def chunked(lst: list[str], size: int = 80):
        for i in range(0, len(lst), size):
            yield lst[i : i + size]

    for batch in chunked(pids, 80):
        in_pids = ",".join(batch)
        try:
            pts = fetch_json(f"{TRANSFEREGOV_BASE}/plano_trabalho_especial?id_plano_acao=in.({in_pids})&limit=500")
            if isinstance(pts, list):
                for pt in pts:
                    pid = pt.get("id_plano_acao")
                    if pid is not None:
                        pt_by_plano[pid] = pt
        except Exception as exc:
            print(f"  [Transferegov] Aviso ao buscar plano_trabalho: {exc}", flush=True)

        try:
            execs = fetch_json(f"{TRANSFEREGOV_BASE}/executor_especial?id_plano_acao=in.({in_pids})&limit=500")
            eids: list[str] = []
            if isinstance(execs, list):
                for ex in execs:
                    pid = ex.get("id_plano_acao")
                    if pid is not None:
                        exec_by_plano.setdefault(pid, []).append(ex)
                    if ex.get("id_executor") is not None:
                        eids.append(str(ex["id_executor"]))
            for ebatch in chunked(eids, 80):
                in_eids = ",".join(ebatch)
                metas = fetch_json(f"{TRANSFEREGOV_BASE}/meta_especial?id_executor=in.({in_eids})&limit=1000")
                if isinstance(metas, list):
                    for m in metas:
                        eid = m.get("id_executor")
                        if eid is not None:
                            metas_by_exec.setdefault(eid, []).append(m)
        except Exception as exc:
            print(f"  [Transferegov] Aviso ao buscar executores/metas: {exc}", flush=True)

        try:
            rels_novo = fetch_json(
                f"{TRANSFEREGOV_BASE}/relatorio_gestao_novo_especial?id_plano_acao=in.({in_pids})&limit=500"
            )
            if isinstance(rels_novo, list):
                for rn in rels_novo:
                    pid = rn.get("id_plano_acao")
                    if pid is not None:
                        rel_novo_by_plano.setdefault(pid, []).append(rn)
        except Exception as exc:
            print(f"  [Transferegov] Aviso ao buscar relatorio_gestao_novo: {exc}", flush=True)

        try:
            rels_ant = fetch_json(
                f"{TRANSFEREGOV_BASE}/relatorio_gestao_especial?id_plano_acao=in.({in_pids})&limit=500"
            )
            if isinstance(rels_ant, list):
                for ra in rels_ant:
                    pid = ra.get("id_plano_acao")
                    if pid is not None:
                        rel_antigo_by_plano.setdefault(pid, []).append(ra)
        except Exception as exc:
            print(f"  [Transferegov] Aviso ao buscar relatorio_gestao: {exc}", flush=True)

    enriched: list[dict[str, Any]] = []
    for p in planos:
        pid = p.get("id_plano_acao")
        emps = empenhos_by_plano.get(pid, [])
        valor_empenhado = sum(parse_brl(e.get("valor_empenho")) for e in emps)
        datas_emp = [str(e.get("data_emissao_empenho"))[:10] for e in emps if e.get("data_emissao_empenho")]

        pt = pt_by_plano.get(pid) or {}
        exs = exec_by_plano.get(pid, [])
        objetos_exec = [
            (ex.get("objeto_executor") or "").strip()
            for ex in exs
            if (ex.get("objeto_executor") or "").strip()
        ]
        metas_plano: list[dict[str, Any]] = []
        for ex in exs:
            for m in metas_by_exec.get(ex.get("id_executor"), []):
                vc = parse_brl(m.get("vl_custeio_emenda_especial_meta"))
                vi = parse_brl(m.get("vl_investimento_emenda_especial_meta"))
                vp = parse_brl(m.get("vl_custeio_recursos_proprios_meta")) + parse_brl(
                    m.get("vl_investimento_recursos_proprios_meta")
                )
                metas_plano.append(
                    {
                        "sequencial": m.get("sequencial_meta") or 0,
                        "nome": (m.get("nome_meta") or "").strip(),
                        "descricao": (m.get("desc_meta") or "").strip(),
                        "unidade": (m.get("un_medida_meta") or "").strip(),
                        "quantidade": float(m.get("qt_uniade_meta") or 0),
                        "valor_custeio": round(vc, 2),
                        "valor_investimento": round(vi, 2),
                        "valor_recursos_proprios": round(vp, 2),
                        "valor_total": round(vc + vi, 2),
                        "prazo_meses": m.get("qt_meses_meta"),
                    }
                )
        metas_plano.sort(key=lambda x: x["sequencial"])

        rels_n = sorted(
            rel_novo_by_plano.get(pid, []),
            key=lambda x: str(x.get("data_e_hora_relatorio_gestao_novo") or ""),
            reverse=True,
        )
        relatorios_gestao = [
            {
                "data": str(rn.get("data_e_hora_relatorio_gestao_novo") or "")[:10],
                "tipo": (rn.get("tipo_relatorio_gestao_novo") or "").strip(),
                "situacao": (rn.get("situacao_relatorio_gestao_novo") or "").strip(),
                "valor_executado": round(parse_brl(rn.get("valor_executado_relatorio_gestao_novo")), 2),
                "valor_pendente": round(parse_brl(rn.get("valor_pendente_relatorio_gestao_novo")), 2),
            }
            for rn in rels_n
        ]
        pareceres = [
            {
                "situacao": (ra.get("situacao_relatorio_gestao") or "").strip(),
                "parecer": (ra.get("parecer_relatorio_gestao") or "").strip(),
            }
            for ra in rel_antigo_by_plano.get(pid, [])
            if (ra.get("parecer_relatorio_gestao") or "").strip()
        ]

        ultimo_rel = relatorios_gestao[0] if relatorios_gestao else None
        custeio = round(parse_brl(p.get("valor_custeio_plano_acao")), 2)
        investimento = round(parse_brl(p.get("valor_investimento_plano_acao")), 2)
        enriched.append(
            {
                "id_plano_acao": pid,
                "codigo_plano_acao": p.get("codigo_plano_acao") or "",
                "ano": p.get("ano_plano_acao") or 0,
                "situacao": p.get("situacao_plano_acao") or "",
                "motivo_impedimento": p.get("motivo_impedimento_plano_acao") or "",
                "autor": (p.get("nome_parlamentar_emenda_plano_acao") or "").strip(),
                "codigo_emenda": (p.get("codigo_emenda_parlamentar_formatado_plano_acao") or "").strip(),
                "areas": (p.get("codigo_descricao_areas_politicas_publicas_plano_acao") or "").strip(),
                "programacao": (p.get("descricao_programacao_orcamentaria_plano_acao") or "").strip(),
                "objeto_executor": " · ".join(dict.fromkeys(objetos_exec)),
                "valor_custeio": custeio,
                "valor_investimento": investimento,
                "valor_total": round(custeio + investimento, 2),
                "valor_empenhado": round(valor_empenhado, 2),
                "valor_executado": ultimo_rel["valor_executado"] if ultimo_rel else None,
                "valor_pendente": ultimo_rel["valor_pendente"] if ultimo_rel else None,
                "data_inicio_execucao": str(pt.get("data_inicio_execucao_plano_trabalho") or "")[:10] or None,
                "data_fim_execucao": str(pt.get("data_fim_execucao_plano_trabalho") or "")[:10] or None,
                "prazo_meses": pt.get("prazo_execucao_meses_plano_trabalho"),
                "ultima_data_empenho": max(datas_emp) if datas_emp else None,
                "qtd_empenhos": len(emps),
                "metas": metas_plano,
                "relatorios_gestao": relatorios_gestao,
                "pareceres": pareceres,
            }
        )

    save_json(DATA_DIR / "transferegov_pix_natal.json", enriched)
    return len(enriched)


def main() -> None:
    parser = argparse.ArgumentParser(description="Coleta emendas parlamentares recebidas por Natal-RN.")
    parser.add_argument("--skip-cgu", action="store_true", help="Reutiliza os arquivos CGU já extraídos em data/emendas/")
    args = parser.parse_args()

    t0 = time.time()
    print("=== Coletor de Emendas Parlamentares — Natal/RN ===", flush=True)
    if args.skip_cgu and (DATA_DIR / "cgu_favorecidos_natal.json").exists():
        cgu_counts = {
            "cgu_diretas": len(json.loads((DATA_DIR / "cgu_emendas_diretas_natal.json").read_text())),
            "cgu_favorecidos": len(json.loads((DATA_DIR / "cgu_favorecidos_natal.json").read_text())),
            "cgu_parcerias": len(json.loads((DATA_DIR / "cgu_parcerias_natal.json").read_text())),
            "cgu_planos_pix": len(json.loads((DATA_DIR / "cgu_planos_pix_natal.json").read_text())),
            "cgu_convenios": len(json.loads((DATA_DIR / "cgu_convenios_natal.json").read_text())),
        }
        print(f"  [CGU] Reutilizando arquivos já extraídos: {cgu_counts}", flush=True)
    else:
        cgu_counts = coletar_cgu()

    pix_count = coletar_transferegov_pix()

    meta = {
        "coletado_em": datetime.now(timezone.utc).isoformat(),
        "duracao_segundos": round(time.time() - t0, 1),
        "fontes": {
            "cgu_portal_transparencia": CGU_ZIP_URL,
            "transferegov_especiais": TRANSFEREGOV_BASE,
            "transparencia_rn_emendas": RN_TRANSPARENCIA_EMENDAS,
        },
        "contagens": {
            **cgu_counts,
            "transferegov_pix": pix_count,
        },
    }
    save_json(DATA_DIR / "coleta_emendas_meta.json", meta)
    print(f"Concluído em {meta['duracao_segundos']}s: {meta['contagens']}", flush=True)


if __name__ == "__main__":
    main()
