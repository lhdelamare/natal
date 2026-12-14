#!/usr/bin/env python3
"""
Processador oficial de dados do Radar Natal (Observatório Cívico de Natal-RN).
Transforma os arquivos brutos baixados do SAPL (data/sapl/) em JSONs leves,
estruturados e 100% fiéis aos dados oficiais em public/data/gestoes/leg-20/.
Classifica TODAS as propostas em 5 grupos simples com a mesma regra para todos os vereadores.
"""

import html as html_lib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "sapl"
EMENDAS_DIR = ROOT / "data" / "emendas"
TRANSP_DIR = ROOT / "data" / "transparencia"
PUBLIC_DATA_DIR = ROOT / "public" / "data"
SAPL_BASE = "https://sapl.natal.rn.leg.br"
GESTAO_ID = "leg-20"
OUT_DIR = PUBLIC_DATA_DIR / "gestoes" / GESTAO_ID
GRUPOS_DIR = OUT_DIR / "grupos"
OUT_DIR.mkdir(parents=True, exist_ok=True)
GRUPOS_DIR.mkdir(parents=True, exist_ok=True)

# Definição oficial e transparente dos 5 grupos (aplicada igualmente a todos os vereadores)
GRUPOS_DEFINICAO = [
    {
        "slug": "melhorias_bairros",
        "titulo": "Pedidos de melhoria nos bairros",
        "resumo": "Pedidos enviados à Prefeitura para obras, manutenção e serviços em ruas, praças, escolas e postos de saúde.",
        "regra": "Requerimentos e indicações que solicitam serviços físicos ou manutenção urbana (asfalto, tapa-buraco, iluminação/LED, limpeza, poda, drenagem, bueiros, lombadas, sinalização, ônibus, água/esgoto, praças, quadras, escolas, creches, UBS ou ofícios a SEINFRA, SEMSUR, URBANA, STTU, CAERN, SMS, SME, SEMDES e SEL).",
        "url_sapl": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=5",
    },
    {
        "slug": "perguntas_cobrancas",
        "titulo": "Perguntas e cobranças",
        "resumo": "Pedidos de informação, esclarecimentos, audiências públicas, fiscalização, cobranças administrativas e moções de repúdio.",
        "regra": "Moções de repúdio ou protesto; requerimentos que pedem informações, esclarecimentos, cópias de documentos, relatórios, prestação de contas, cronogramas, audiências públicas, sessões populares, concursos públicos, convocação ou fiscalização; e indicações gerais ao Executivo sem endereço físico de obra.",
        "url_sapl": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=5",
    },
    {
        "slug": "homenagens",
        "titulo": "Homenagens",
        "resumo": "Parabéns, aplausos, pesar, títulos de cidadão, comendas, nomes de rua ou prédio público e datas comemorativas.",
        "regra": "Verificado primeiro para todos os tipos (inclusive Projetos de Lei e Requerimentos): inclui moções de aplauso, congratulações, louvor ou pesar; títulos de cidadão natalense; comendas e medalhas; sessões solenes; textos que dão nome a rua, praça, escola ou prédio público; e textos que criam dia, semana ou mês comemorativo no calendário oficial.",
        "url_sapl": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=8",
    },
    {
        "slug": "propostas_lei",
        "titulo": "Propostas de lei",
        "resumo": "Projetos que criam ou alteram leis e regras oficiais para a cidade (já descontadas as homenagens).",
        "regra": "Projetos de Lei (PL), Projetos de Lei Complementar (PLC), Propostas de Emenda à Lei Orgânica (PELO), Substitutivos (PLSUB), Projetos de Decreto Legislativo (PDL) e Projetos de Resolução (PR) que não foram enquadrados como homenagem na etapa anterior.",
        "url_sapl": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=1",
    },
    {
        "slug": "outros",
        "titulo": "Outros",
        "resumo": "Emendas ao orçamento ou a projetos, pareceres de comissões, processos/vetos, frentes parlamentares e atos internos.",
        "regra": "Todo registro oficial que não entra nos 4 grupos acima: emendas orçamentárias, impositivas, ao PPA e a projetos de lei; pareceres técnicos de comissões (PRC); processos e vetos (PROC); recursos (REC); e pedidos internos de criação ou reabertura de frentes parlamentares.",
        "url_sapl": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia",
    },
]

# Bairros oficiais de Natal-RN (36 bairros oficiais + conjuntos muito citados)
BAIRROS_NATAL = [
    "Ponta Negra", "Alecrim", "Lagoa Nova", "Tirol", "Petrópolis", "Ribeira",
    "Rocas", "Santos Reis", "Praia do Meio", "Areia Preta", "Mãe Luíza",
    "Cidade Alta", "Barro Vermelho", "Lagoa Seca", "Quintas", "Dix-Sept Rosado",
    "Bom Pastor", "Nossa Senhora de Nazaré", "Nordeste", "Cidade Nova",
    "Felipe Camarão", "Guarapes", "Planalto", "Cidade da Esperança",
    "Candelária", "Capim Macio", "Neópolis", "Pitimbu", "Nova Descoberta",
    "Igapó", "Potengi", "Nossa Senhora da Apresentação", "Pajuçara",
    "Lagoa Azul", "Redinha", "Salinas",
    "Parque dos Coqueiros", "Soledade", "Panatis", "Gramoré", "Cidade Satélite",
    "Nova Natal", "Santarem", "Santarém", "Vila de Ponta Negra", "Pirangi",
    "Mirassol", "Morro Branco", "Jiqui", "San Vale",
]

TEMAS_REGRAS = [
    ("infraestrutura", "Ruas, asfalto e bueiros", [
        "asfalto", "paviment", "tapa-buraco", "tapa buraco", "buraco", "calçamento",
        "calcamento", "drenagem", "bueiro", "galeria", "boca de lobo", "recapeamento",
        "seinfra", "alagamento", "meio-fio", "sarjeta", "lagoa de captação", "lagoa de captacao",
    ]),
    ("limpeza", "Limpeza, lixo e poda", [
        "urbana", "limpeza", "varrição", "varricao", "capinação", "capinacao",
        "entulho", "lixo", "poda", "árvore", "arvore", "terreno baldio", "meio ambiente",
        "ambiental", "coleta", "reciclagem", "descarte", "roçagem", "rocagem",
    ]),
    ("iluminacao", "Iluminação e praças", [
        "semsur", "iluminação", "iluminacao", "luminária", "luminaria", "poste",
        "lâmpada", "lampada", "led", "praça", "praca", "quadra", "academia ao ar livre",
        "parque", "cemitério", "cemiterio", "mercado público",
    ]),
    ("transito", "Trânsito e ônibus", [
        "sttu", "trânsito", "transito", "lombada", "faixa de pedestre", "semáforo",
        "semaforo", "sinalização", "sinalizacao", "ônibus", "onibus", "transporte",
        "ciclovia", "estacionamento", "mobilidade", "abrigo de passageiro", "parada de ônibus",
    ]),
    ("saude", "Saúde", [
        "saúde", "saude", "ubs", "upa", "hospital", "médico", "medico", "medicamento",
        "vacina", "enferm", "sus", "sms", "caps", "posto de saúde", "exame", "autis",
        "tea", "saúde mental", "odontol", "dengue",
    ]),
    ("educacao", "Escolas e creches", [
        "educação", "educacao", "escola", "creche", "cmei", "professor", "aluno",
        "estudante", "ensino", "sme", "merenda", "alfabetiz", "universit", "bibliotec",
    ]),
    ("saneamento", "Água e esgoto", [
        "caern", "água", "agua", "esgoto", "vazamento", "saneamento", "abastecimento",
        "adutora", "poço", "poco",
    ]),
    ("seguranca", "Segurança", [
        "guarda municipal", "segurança", "seguranca", "policiamento", "ronda",
        "violência", "violencia", "patrulha", "câmera", "camera", "monitoramento",
        "defesa civil", "semdes",
    ]),
    ("orcamento", "Dinheiro público e impostos", [
        "orçamento", "orcamento", "loa", "ldo", "ppa", "iptu", "iss", "imposto",
        "taxa", "isenção", "isencao", "tribut", "emenda", "crédito", "credito",
        "financeir", "fiscal", "patrimônio", "permuta", "servidor", "salário",
    ]),
    ("direitos", "Direitos, cultura e esporte", [
        "mulher", "idoso", "criança", "crianca", "deficiência", "deficiencia", "pcd",
        "acessibilidade", "cultura", "esporte", "turismo", "lazer", "juventude",
        "animal", "animais", "pet", "assistência social", "assistencia social", "habitação",
    ]),
    ("homenagens", "Homenagens e datas", [
        "título de cidad", "titulo de cidad", "comenda", "medalha", "moção", "mocao",
        "aplausos", "congratula", "pesar", "dia municipal", "semana municipal",
        "denominação", "denominacao", "denomina", "homenagem", "honra ao mérito",
    ]),
]

# Regras determinísticas de classificação dos 5 grupos
RE_NOME_LOCAL = re.compile(
    r"\b(denominacao|denomina|passa a denominar|passa a chamar|da o nome|da nome|altera o nome|altera a denominacao)\b.{0,55}\b(rua|avenida|av\.|travessa|praca|quadra|escola|creche|cmei|ubs|unidade|posto|ginasio|estadio|parque|largo|viaduto|ponte|espaco|logradouro|via publica|centro|mercado|complexo|arena|alameda|estrada|conjunto|loteamento|hospital|upa|auditorio|teatro|biblioteca|cemiterio)\b"
)
RE_NOME_LOCAL_INV = re.compile(
    r"\b(rua|avenida|travessa|praca|quadra|escola|creche|cmei|ubs|ginasio|parque|viaduto|espaco|logradouro|via publica)\b.{0,45}\b(denominacao|passa a denominar|passa a chamar|recebe o nome|tera o nome)\b"
)
RE_DATA_COMEM = re.compile(
    r"\b(dia municipal|semana municipal|mes municipal|ano municipal|calendario oficial|calendario de eventos|inclui no calendario|incluir no calendario|institui o dia|cria o dia|institui a semana|cria a semana|institui o mes|comemorad[oa] anualmente)\b"
)
HOMENAGEM_KWS = [
    "titulo de cidadao", "titulo de cidada", "titulo honorifico", "cidadao natalense", "cidada natalense",
    "mocao de aplauso", "mocao de congratula", "mocao de louvor", "mocao de pesar", "voto de aplauso",
    "voto de congratula", "voto de louvor", "voto de pesar", "congratulacoes e aplausos",
    "aplausos e congratulacoes", "congratulacoes", "pesar pelo falecimento", "condolencias",
    "comenda ", "medalha ", "honra ao merito", "homenagem ", "homenagear", "sessao solene",
    "solenidade em homenagem", "solenidade alusiva", "solenidade do dia", "parabeniza", "felicitacoes",
]
PERGUNTA_FORTE_KWS = [
    "informacoes", "informacao sobre", "esclarecimentos", "esclarecimento", "explicacoes",
    "prestacao de contas", "audiencia publica", "sessao popular", "copia do ", "copia de ",
    "copia integral", "relatorio ", "cronograma", "convocacao", "convocar", "transparencia",
    "cumprimento da lei", "regulamentacao da lei", "concurso publico", "processo seletivo",
    "prorrogacao do concurso", "pagamento de ", "repasse de ", "reajuste ", "justificativa ",
    "motivo pelo qual", "reuniao tecnica", "reuniao para tratar", "licitacao", "quadro de servidores",
    "repudio", "protesto",
]
BAIRRO_MELHORIA_KWS = [
    "asfalto", "asfaltica", "paviment", "tapa-buraco", "tapa buraco", "buraco", "calcamento",
    "drenagem", "bueiro", "galeria", "boca de lobo", "recapeamento", "meio-fio", "sarjeta",
    "limpeza", "varricao", "capinacao", "entulho", "lixo", "poda", "rocagem", "arvore",
    "iluminacao", "luminaria", "poste", "lampada", "led", "praca", "quadra", "academia ao ar livre",
    "lombada", "faixa de pedestre", "semaforo", "sinalizacao", "onibus", "abrigo", "parada de onibus",
    "ciclovia", "transito", "esgoto", "vazamento", "agua potavel", "saneamento", "adutora",
    "reforma", "construcao", "manutencao", "revitalizacao", "recuperacao", "instalacao",
    "implantacao", "substituicao", "reparo", "desobstrucao", "patrolamento", "terraplanagem",
    "lagoa de captacao", "ronda", "policiamento", "guarda municipal", "camera de seguranca",
    "ubs", "posto de saude", "escola", "creche", "cmei", "medicamento", "seinfra", "semsur",
    "urbana", "sttu", "caern", "sel", "sms", "sme", "semdes",
]
PL_SIGLAS = {"PL", "PLC", "PELO", "PLSUB", "PDL", "PR"}


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text or "")
        if unicodedata.category(c) != "Mn"
    )


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def https_url(url):
    if not url:
        return None
    return url.replace("http://sapl.natal.rn.leg.br", "https://sapl.natal.rn.leg.br")


def load_raw(name: str, optional: bool = False):
    p = RAW_DIR / name
    if not p.exists():
        if optional:
            return []
        raise FileNotFoundError(p)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_emenda_raw(name: str):
    p = EMENDAS_DIR / name
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_transp_raw(name: str):
    p = TRANSP_DIR / name
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def clean_rich_text(raw: str) -> str:
    if not raw:
        return ""
    txt = re.sub(r"<(br|p|div|li|tr|h[1-6])[^>]*>", "\n", raw, flags=re.IGNORECASE)
    txt = re.sub(r"</(p|div|li|tr|h[1-6])>", "\n", txt, flags=re.IGNORECASE)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html_lib.unescape(txt)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in txt.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines).strip()


def classificar_grupo(sigla: str, ementa: str) -> str:
    """
    Regra única e determinística aplicada a TODAS as propostas de TODOS os vereadores.
    Ordem de prioridade:
      1. homenagens
      2. propostas_lei
      3. perguntas_cobrancas / melhorias_bairros (para REQ e ID)
      4. outros
    """
    e = norm(ementa)

    # 1. Homenagens (checado antes de PL/REQ porque homenagens aparecem em vários tipos)
    if sigla == "Moção":
        return "perguntas_cobrancas" if ("repudio" in e or "protesto" in e) else "homenagens"

    if sigla in ("PL", "PLC", "PDL", "PR", "REQ", "ID", "PLSUB"):
        is_hom = (
            any(k in e for k in HOMENAGEM_KWS)
            or bool(RE_NOME_LOCAL.search(e))
            or bool(RE_NOME_LOCAL_INV.search(e))
            or bool(RE_DATA_COMEM.search(e))
        )
        if is_hom and "repudio" not in e and "protesto" not in e:
            return "homenagens"

    # 2. Propostas de lei (textos com força de lei ou norma municipal, descontadas homenagens)
    if sigla in PL_SIGLAS:
        return "propostas_lei"

    # 3. Requerimentos e Indicações -> Perguntas/cobranças vs Pedidos de melhoria nos bairros
    if sigla == "REQ":
        if "frente parlamentar" in e or "comissao especial" in e:
            return "outros"
        if any(k in e for k in PERGUNTA_FORTE_KWS):
            return "perguntas_cobrancas"
        if any(k in e for k in BAIRRO_MELHORIA_KWS):
            return "melhorias_bairros"
        if any(k in e for k in ("fiscaliz", "providenc", "cobr", "solicitando", "solicita")):
            return "perguntas_cobrancas"
        return "outros"

    if sigla == "ID":
        if any(k in e for k in ("rua ", "avenida ", "bairro ", "tapa-buraco", "asfalto", "iluminacao", "lombada", "praca ", "quadra ")):
            return "melhorias_bairros"
        return "perguntas_cobrancas"

    # 4. Outros (Emendas, Pareceres de comissões, Processos/Vetos, Recursos)
    return "outros"


BAIRROS_NORM = sorted(
    [(b, re.compile(r"(?<![a-z0-9])" + re.escape(norm(b)) + r"(?![a-z0-9])")) for b in BAIRROS_NATAL],
    key=lambda x: len(x[0]),
    reverse=True,
)
BAIRRO_CANON = {"Santarem": "Santarém", "Vila de Ponta Negra": "Ponta Negra"}

STREET_RE = re.compile(
    r"\b((?:Rua|Avenida|Av\.|Travessa|Tv\.|Alameda|Estrada)\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç0-9\.\-\s]{3,52}?)(?=\s*(?:,|\bn[º°\.]|\bno\s+bairro|\bna\s+altura|\bbairro\b|\bconjunto\b|\bconj\.|\bcep\b|\(|\bem\s+frente|\besquina|\bentre\b|\baté\b|\bpróximo|\bproximo|\blocalizad|\bsituad|\bnatal\b|\.|;|$))",
    re.IGNORECASE,
)

TIPO_PEDIDO_REGRAS = [
    ("drenagem_bueiro", "Bueiro, boca de lobo e drenagem", ["bueiro", "boca de lobo", "galeria", "drenagem", "alagamento", "lagoa de captacao", "desobstrucao", "sarjeta"]),
    ("tapa_buraco_asfalto", "Asfalto, calçamento e tapa-buraco", ["tapa-buraco", "tapa buraco", "buraco", "asfalto", "asfaltica", "paviment", "calcamento", "recapeamento", "patrolamento", "terraplanagem", "meio-fio"]),
    ("limpeza_capinacao", "Limpeza, capinação, lixo e poda", ["limpeza", "varricao", "capinacao", "rocagem", "entulho", "lixo", "poda", "arvore", "urbana", "terreno baldio"]),
    ("iluminacao", "Iluminação pública e postes", ["iluminacao", "luminaria", "poste", "lampada", "led", "luz ", "semsur"]),
    ("transito_lombada", "Lombada, faixa e sinalização de trânsito", ["lombada", "faixa de pedestre", "semaforo", "sinalizacao", "transito", "redutor de velocidade", "sttu", "estacionamento"]),
    ("transporte_onibus", "Ônibus e paradas", ["onibus", "parada de onibus", "abrigo de passageiro", "linha de onibus", "transporte coletivo"]),
    ("agua_esgoto", "Água, esgoto e vazamento", ["caern", "esgoto", "vazamento", "agua potavel", "saneamento", "adutora"]),
    ("praca_quadra", "Praças, quadras e áreas de lazer", ["praca", "quadra", "academia ao ar livre", "parque", "campo de futebol", "areninha", "parquinho"]),
    ("saude_ubs", "Posto de saúde e atendimento", ["ubs", "upa", "posto de saude", "unidade de saude", "medicamento", "hospital", "medico", "dentista"]),
    ("escola_creche", "Escolas e creches", ["escola", "creche", "cmei", "sala de aula", "merenda"]),
    ("seguranca_ronda", "Ronda e segurança", ["ronda", "policiamento", "guarda municipal", "camera", "monitoramento"]),
]


def detect_tipo_pedido(ementa: str):
    e = norm(ementa)
    for slug, label, kws in TIPO_PEDIDO_REGRAS:
        if any(k in e for k in kws):
            return slug, label
    return "outro_servico", "Outros serviços urbanos"


def pick_best_street_display(names: list):
    counts = Counter(names)
    # Prefere a grafia mais frequente; em empate, prefere a que tem acentuação (ex: Caicós > Caicos)
    return max(
        counts.keys(),
        key=lambda s: (counts[s], any(ord(c) > 127 for c in s), len(s)),
    )


def detect_bairro(ementa: str):
    n = norm(ementa)
    for b, rx in BAIRROS_NORM:
        if rx.search(n):
            return BAIRRO_CANON.get(b, b)
    return None


def detect_rua(ementa: str):
    m = STREET_RE.search(ementa or "")
    if not m:
        return None
    rua = re.sub(r"\s+", " ", m.group(1)).strip(" ,.-;:")
    rua = re.sub(r"^Av\.?\s+", "Avenida ", rua, flags=re.IGNORECASE)
    rua = re.sub(r"^Tv\.?\s+", "Travessa ", rua, flags=re.IGNORECASE)
    if len(rua) < 7 or len(rua) > 55:
        return None
    if norm(rua) in ("rua principal", "avenida principal", "rua publica", "rua projetada"):
        return None
    return rua


def detect_tema(ementa: str, tipo_sigla: str):
    n = norm(ementa)
    if tipo_sigla in ("Moção", "PDL"):
        return "homenagens"
    scores = {}
    for slug, _label, kws in TEMAS_REGRAS:
        hits = sum(1 for kw in kws if kw in n)
        if hits:
            scores[slug] = hits
    if not scores:
        return "outros"
    best = max(scores.items(), key=lambda kv: (kv[1], 1 if kv[0] != "homenagens" else 0))
    return best[0]


def build_councilor_aliases(parlamentares_leg20):
    aliases = {}
    for p in parlamentares_leg20:
        pid = p["id"]
        np_norm = norm(p["nome_parlamentar"])
        nc_norm = norm(p.get("nome_completo") or "")
        aliases[np_norm] = pid
        if nc_norm:
            aliases[nc_norm] = pid
        parts = np_norm.split()
        if len(parts) >= 2:
            aliases[" ".join(parts[:2])] = pid
        if "faustino" in np_norm:
            for a in ["faustino", "matheus faustino", "mateus faustino"]:
                aliases[a] = pid
        elif "brisa" in np_norm:
            for a in ["brisa", "brisa bracchi", "brisa bracci", "brisa brachi"]:
                aliases[a] = pid
        elif "samanda" in np_norm:
            for a in ["samanda", "samanda alves"]:
                aliases[a] = pid
        elif "thabatta" in np_norm:
            for a in ["thabatta", "thabata", "thabataa", "tabatha", "thabatha", "tabata", "thabatta pimenta", "thabata pimenta", "thabatha pimenta", "thabataa pimennta"]:
                aliases[a] = pid
        elif "daniel valenca" in np_norm:
            aliases["daniel valenca"] = pid
        elif "daniell rendall" in np_norm:
            for a in ["daniell rendall", "daniell rendal", "daniel rendall", "daniel rendal", "rendall", "rendal"]:
                aliases[a] = pid
        elif "daniel santiago" in np_norm:
            aliases["daniel santiago"] = pid
        elif "tony henrique" in np_norm:
            for a in ["tony henrique", "tony herinque", "tony"]:
                aliases[a] = pid
        elif "pedro henrique" in np_norm:
            for a in ["pedro henrique", "pedro herinque"]:
                aliases[a] = pid
        elif "leo souza" in np_norm:
            for a in ["leo souza", "leo sousa", "leo"]:
                aliases[a] = pid
        elif "subtenente eliabe" in np_norm:
            for a in ["subtenente eliabe", "sub tenente eliabe", "sub tenente eliab", "sub eliabe", "eliabe", "eliab"]:
                aliases[a] = pid
        elif "anne lagartixa" in np_norm:
            for a in ["anne lagartixa", "anne largatixa", "ane lagartixa", "lagartixa", "largatixa", "anne"]:
                aliases[a] = pid
        elif "tercio" in np_norm:
            for a in ["tercio tinoco", "tercio"]:
                aliases[a] = pid
        elif "tarcio" in np_norm:
            for a in ["tarcio de eudiane", "tarcio"]:
                aliases[a] = pid
        elif "claudio custodio" in np_norm:
            aliases["claudio custodio"] = pid
        elif "cleiton" in np_norm:
            for a in ["cleiton da policlinica", "cleiton"]:
                aliases[a] = pid
        elif "irapoa" in np_norm:
            for a in ["irapoa nobrega", "irapoa"]:
                aliases[a] = pid
        elif "fulvio" in np_norm:
            for a in ["fulvio saulo", "fulvio"]:
                aliases[a] = pid
        elif "eribaldo" in np_norm:
            for a in ["eribaldo medeiros", "eribaldo"]:
                aliases[a] = pid
        elif "eriko" in np_norm:
            for a in ["eriko jacome", "eriko"]:
                aliases[a] = pid
        elif "herberth" in np_norm:
            for a in ["herberth sena", "herbert sena", "herberth"]:
                aliases[a] = pid
        elif "kleber" in np_norm:
            for a in ["kleber fernandes", "kleber"]:
                aliases[a] = pid
        elif "luciano" in np_norm:
            for a in ["luciano nascimento", "luciano"]:
                aliases[a] = pid
        elif "preto aquino" in np_norm:
            for a in ["preto aquino", "preto"]:
                aliases[a] = pid
        elif "robson carvalho" in np_norm:
            for a in ["robson carvalho", "robson"]:
                aliases[a] = pid
        elif "aldo clemente" in np_norm:
            for a in ["aldo clemente", "aldo"]:
                aliases[a] = pid
        elif "camila araujo" in np_norm:
            for a in ["camila araujo", "camila"]:
                aliases[a] = pid
        elif "nina souza" in np_norm:
            for a in ["nina souza", "nina"]:
                aliases[a] = pid
        elif "joao batista" in np_norm:
            for a in ["joao batista torres", "joao batista"]:
                aliases[a] = pid
        elif "chagas catarino" in np_norm:
            for a in ["chagas catarino", "chagas"]:
                aliases[a] = pid
    return aliases


def parse_observacao_votos(obs: str, n_nao: int, n_abs: int, aliases: dict, presentes_od: set):
    if not obs or (n_nao == 0 and n_abs == 0):
        return [], []

    sorted_aliases = sorted(aliases.keys(), key=len, reverse=True)

    def find_ids_in_segment(seg: str):
        nseg = norm(seg)
        found = []
        used_spans = []
        for alias in sorted_aliases:
            rx = re.compile(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])")
            for m in rx.finditer(nseg):
                span = m.span()
                if any(not (span[1] <= s0 or span[0] >= s1) for s0, s1 in used_spans):
                    continue
                pid = aliases[alias]
                if pid not in found:
                    found.append(pid)
                used_spans.append(span)
        if re.search(r"(?<![a-z0-9])daniel(?![a-z0-9])", nseg):
            daniel_ids = {aliases.get("daniel valenca"), aliases.get("daniel santiago"), aliases.get("daniell rendall")}
            if not any(pid in daniel_ids for pid in found):
                dv = aliases.get("daniel valenca")
                if dv and (dv in presentes_od or "samanda" in nseg or "brisa" in nseg):
                    found.append(dv)
        return found

    contrarios = []
    abstencoes = []

    def is_ignored_clause(text: str) -> bool:
        nt = norm(text)
        return any(
            kw in nt
            for kw in (
                "orienta",
                "aprovado sem as emendas",
                "sem as emendas",
                "subscricao",
                "voto favoravel",
                "votos favoraveis",
                "optaram pelo arquivamento",
            )
        )

    if n_nao > 0 and n_abs == 0:
        lines = [ln for ln in re.split(r"[\r\n]+", obs) if not is_ignored_clause(ln)]
        contrarios = find_ids_in_segment(" ".join(lines))
    elif n_abs > 0 and n_nao == 0:
        lines = [ln for ln in re.split(r"[\r\n]+", obs) if not is_ignored_clause(ln)]
        abstencoes = find_ids_in_segment(" ".join(lines))
    else:
        chunks = re.split(r"[\r\n\.]+|(?=\babsten[cç])|(?=\b(?:votos?\s+)?contr[aá]ri)|(?=\bvotos?\s+n[aã]o\b)", obs, flags=re.IGNORECASE)
        current_bucket = None
        for ch in chunks:
            nch = norm(ch)
            if not nch or is_ignored_clause(ch):
                continue
            if "abstenc" in nch or "abstev" in nch:
                current_bucket = "abs"
            elif "contrar" in nch or "contrai" in nch or "voto nao" in nch or "votos nao" in nch or "derrubada" in nch:
                current_bucket = "nao"
            ids = find_ids_in_segment(ch)
            if current_bucket == "abs":
                for pid in ids:
                    if pid not in abstencoes:
                        abstencoes.append(pid)
            elif current_bucket == "nao":
                for pid in ids:
                    if pid not in contrarios:
                        contrarios.append(pid)

    return contrarios, abstencoes


def clean_bio(bio: str) -> str:
    if not bio:
        return ""
    text = re.sub(r"<[^>]+>", " ", bio)
    return re.sub(r"\s+", " ", text).strip()


def process_emendas_natal(
    vereadores_out: list,
    todas_mat: list,
    autores_raw: dict,
    autor_to_parl: dict,
    now_iso: str,
):
    """Consolida emendas federais (CGU + Transferegov), municipais (SAPL Natal EImp/EMEMD) e referência estadual RN."""
    cgu_fav = load_emenda_raw("cgu_favorecidos_natal.json")
    cgu_diretas = load_emenda_raw("cgu_emendas_diretas_natal.json")
    cgu_parcerias = load_emenda_raw("cgu_parcerias_natal.json")
    cgu_planos_pix = load_emenda_raw("cgu_planos_pix_natal.json")
    cgu_convenios = load_emenda_raw("cgu_convenios_natal.json")
    tg_pix = load_emenda_raw("transferegov_pix_natal.json")

    if not cgu_fav and not tg_pix:
        return None, None, {}

    repasses_clean = []
    por_ano_map = defaultdict(lambda: {"ano": 0, "total_recebido": 0.0, "qtd_repasses": 0, "autores": set()})
    total_geral = 0.0
    total_25_26 = 0.0
    total_2025 = 0.0
    total_2026 = 0.0
    qtd_25_26 = 0
    autores_25_26_tot = defaultdict(lambda: {"autor": "", "total": 0.0, "qtd": 0})
    areas_25_26_tot = defaultdict(float)
    favs_25_26 = set()

    for r in cgu_fav:
        val = round(float(r.get("valor_recebido") or 0.0), 2)
        if val <= 0:
            continue
        ano = int(r.get("ano") or 0)
        mes = int(r.get("mes") or 0)
        autor = (r.get("autor") or "Sem informação").strip()
        funcao = (r.get("funcao") or "Não informada").strip()
        fav = (r.get("favorecido") or "").strip()

        total_geral += val
        if ano:
            pa = por_ano_map[ano]
            pa["ano"] = ano
            pa["total_recebido"] += val
            pa["qtd_repasses"] += 1
            if autor and autor != "Sem informação":
                pa["autores"].add(autor)

        if ano in (2025, 2026):
            total_25_26 += val
            qtd_25_26 += 1
            if ano == 2025:
                total_2025 += val
            else:
                total_2026 += val
            if autor and autor != "Sem informação":
                a_st = autores_25_26_tot[autor]
                a_st["autor"] = autor
                a_st["total"] += val
                a_st["qtd"] += 1
            areas_25_26_tot[funcao] += val
            if fav:
                favs_25_26.add(fav)

        repasses_clean.append({
            "codigo_emenda": r.get("codigo_emenda") or "",
            "ano_emenda": int(r.get("ano_emenda") or ano),
            "ano": ano,
            "mes": mes,
            "autor": autor,
            "tipo": r.get("tipo") or "",
            "funcao": funcao,
            "subfuncao": r.get("subfuncao") or "",
            "acao": r.get("acao") or "",
            "favorecido": fav,
            "natureza_juridica": r.get("natureza_juridica") or "",
            "valor_recebido": val,
        })

    repasses_clean.sort(key=lambda x: (x["ano"], x["mes"], x["valor_recebido"]), reverse=True)
    por_ano_list = [
        {
            "ano": ano,
            "total_recebido": round(v["total_recebido"], 2),
            "qtd_repasses": v["qtd_repasses"],
            "qtd_autores": len(v["autores"]),
        }
        for ano, v in sorted(por_ano_map.items(), reverse=True)
    ]

    cgu_pix_by_plano = {}
    cgu_pix_by_emenda = {}
    for cp in cgu_planos_pix:
        pa_raw = (cp.get("plano_acao") or "").split("/")[0].strip()
        if pa_raw:
            cgu_pix_by_plano.setdefault(pa_raw, []).append(cp)
        ce = (cp.get("codigo_emenda") or "").strip()
        if ce:
            cgu_pix_by_emenda.setdefault(ce, []).append(cp)

    pix_merged = []
    seen_cod_plano = set()
    for tp in tg_pix:
        cod_pa = (tp.get("codigo_plano_acao") or "").strip()
        cod_em_raw = (tp.get("codigo_emenda") or "").strip()
        cod_em = cod_em_raw.split("-")[0].strip() if cod_em_raw else ""
        seen_cod_plano.add(cod_pa)
        matches = cgu_pix_by_plano.get(cod_pa) or cgu_pix_by_emenda.get(cod_em) or []
        objetos = []
        sit_pt = ""
        for m in matches:
            obj = (m.get("objeto") or "").strip()
            if obj and obj not in objetos:
                objetos.append(obj)
            if not sit_pt and m.get("situacao_plano_trabalho"):
                sit_pt = m["situacao_plano_trabalho"]

        obj_cgu = " · ".join(objetos)
        obj_exec = (tp.get("objeto_executor") or "").strip()
        objeto_final = obj_cgu or obj_exec

        pix_merged.append({
            "codigo_plano_acao": cod_pa,
            "codigo_emenda": cod_em,
            "ano": int(tp.get("ano") or 0),
            "autor": (tp.get("autor") or "").strip(),
            "situacao": (tp.get("situacao") or "").strip(),
            "situacao_plano_trabalho": sit_pt,
            "motivo_impedimento": (tp.get("motivo_impedimento") or "").strip(),
            "areas": (tp.get("areas") or "").strip(),
            "objeto": objeto_final,
            "valor_custeio": round(float(tp.get("valor_custeio") or 0.0), 2),
            "valor_investimento": round(float(tp.get("valor_investimento") or 0.0), 2),
            "valor_total": round(float(tp.get("valor_total") or 0.0), 2),
            "valor_empenhado": round(float(tp.get("valor_empenhado") or 0.0), 2),
            "valor_executado": tp.get("valor_executado"),
            "valor_pendente": tp.get("valor_pendente"),
            "data_inicio_execucao": tp.get("data_inicio_execucao"),
            "data_fim_execucao": tp.get("data_fim_execucao"),
            "ultima_data_empenho": tp.get("ultima_data_empenho"),
            "metas": tp.get("metas") or [],
            "relatorios_gestao": tp.get("relatorios_gestao") or [],
            "pareceres": tp.get("pareceres") or [],
        })

    for cp in cgu_planos_pix:
        pa_raw = (cp.get("plano_acao") or "").split("/")[0].strip()
        if pa_raw and pa_raw in seen_cod_plano:
            continue
        pix_merged.append({
            "codigo_plano_acao": pa_raw,
            "codigo_emenda": (cp.get("codigo_emenda") or "").strip(),
            "ano": int(cp.get("ano") or 0),
            "autor": (cp.get("autor") or "").strip(),
            "situacao": (cp.get("situacao_plano_acao") or "").strip(),
            "situacao_plano_trabalho": (cp.get("situacao_plano_trabalho") or "").strip(),
            "motivo_impedimento": "",
            "areas": "",
            "objeto": (cp.get("objeto") or "").strip(),
            "valor_custeio": 0.0,
            "valor_investimento": 0.0,
            "valor_total": round(float(cp.get("valor") or 0.0), 2),
            "valor_empenhado": 0.0,
            "valor_executado": None,
            "valor_pendente": None,
            "data_inicio_execucao": None,
            "data_fim_execucao": None,
            "ultima_data_empenho": None,
            "metas": [],
            "relatorios_gestao": [],
            "pareceres": [],
        })

    pix_merged.sort(key=lambda x: (x["ano"], x["valor_total"]), reverse=True)
    pix_25_26 = [p for p in pix_merged if p["ano"] in (2025, 2026)]
    pix_total_25_26 = round(sum(p["valor_total"] for p in pix_25_26), 2)
    pix_emp_25_26 = round(sum(p["valor_empenhado"] for p in pix_25_26), 2)
    pix_imp_25_26 = sum(1 for p in pix_25_26 if "IMPED" in p["situacao"].upper())

    parcerias_clean = sorted(
        cgu_parcerias,
        key=lambda x: (int(x.get("ano") or 0), float(x.get("valor") or 0.0)),
        reverse=True,
    )
    parcerias_total = round(sum(float(x.get("valor") or 0.0) for x in parcerias_clean), 2)

    convenios_clean = sorted(
        cgu_convenios,
        key=lambda x: float(x.get("valor") or 0.0),
        reverse=True,
    )

    # Municipal — Emendas Impositivas (tipo=26 EImp) e Emendas Orçamentárias (tipo=19 EMEMD) no SAPL de Natal
    ver_by_id = {v["id"]: v for v in vereadores_out}
    mun_by_parl = defaultdict(lambda: {"qtd_2025": 0, "qtd_2026": 0, "total": 0})
    mun_itens = []
    for m in todas_mat:
        if m.get("tipo") not in (26, 19):
            continue
        ano_m = int(m.get("ano") or 0)
        auts = m.get("autores") or []
        parl_id = None
        autor_nome = ""
        for aid in auts:
            if aid in autor_to_parl and autor_to_parl[aid] in ver_by_id:
                parl_id = autor_to_parl[aid]
                autor_nome = ver_by_id[parl_id]["nome"]
                break
            elif aid in autores_raw and not autor_nome:
                autor_nome = autores_raw[aid].get("nome") or ""

        if parl_id is not None:
            st_p = mun_by_parl[parl_id]
            st_p["total"] += 1
            if ano_m == 2025:
                st_p["qtd_2025"] += 1
            elif ano_m == 2026:
                st_p["qtd_2026"] += 1

        mun_itens.append({
            "id": m["id"],
            "titulo": m.get("__str__") or f"Emenda {m.get('numero', '')}/{ano_m}",
            "ano": ano_m,
            "data": m.get("data_apresentacao"),
            "ementa": re.sub(r"\s+", " ", (m.get("ementa") or "").strip()),
            "autor_nome": autor_nome or "Câmara Municipal do Natal",
            "parl_id": parl_id,
            "url_sapl": f"{SAPL_BASE}/materia/{m['id']}",
        })

    mun_itens.sort(key=lambda x: (x.get("data") or "", x["id"]), reverse=True)
    mun_por_vereador = []
    emendas_mun_by_parl = {}
    for pid, st_p in mun_by_parl.items():
        v = ver_by_id[pid]
        mun_por_vereador.append({
            "id": pid,
            "nome": v["nome"],
            "partido": v["partido"],
            "foto": v["foto"],
            "ativo": v["ativo"],
            "qtd_2025": st_p["qtd_2025"],
            "qtd_2026": st_p["qtd_2026"],
            "total": st_p["total"],
        })
        emendas_mun_by_parl[pid] = st_p["total"]
    mun_por_vereador.sort(key=lambda x: (-x["total"], x["nome"]))

    top_autores_25_26 = sorted(
        [{"autor": k, "total": round(v["total"], 2), "qtd": v["qtd"]} for k, v in autores_25_26_tot.items()],
        key=lambda x: -x["total"],
    )
    top_areas_25_26 = sorted(
        [{"funcao": k, "total": round(v, 2)} for k, v in areas_25_26_tot.items()],
        key=lambda x: -x["total"],
    )

    emendas_out = {
        "atualizado_em": now_iso,
        "fontes": {
            "cgu_portal_transparencia": "https://portaldatransparencia.gov.br/emendas",
            "transferegov_especiais": "https://api-publica.transferegov.gestao.gov.br/",
            "prefeitura_emendas_impositivas": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=26",
            "transparencia_estadual_emendas": "https://transparencia.rn.gov.br/emendas-estado",
            "sapl_natal": f"{SAPL_BASE}/",
        },
        "federal": {
            "totais": {
                "total_recebido_geral": round(total_geral, 2),
                "total_recebido_2025_2026": round(total_25_26, 2),
                "total_recebido_2025": round(total_2025, 2),
                "total_recebido_2026": round(total_2026, 2),
                "qtd_repasses_geral": len(repasses_clean),
                "qtd_repasses_2025_2026": qtd_25_26,
                "qtd_autores_2025_2026": len(autores_25_26_tot),
                "qtd_favorecidos_2025_2026": len(favs_25_26),
                "pix_total_indicado_2025_2026": pix_total_25_26,
                "pix_total_empenhado_2025_2026": pix_emp_25_26,
                "pix_qtd_2025_2026": len(pix_25_26),
                "pix_impedidas_2025_2026": pix_imp_25_26,
                "parcerias_total": parcerias_total,
                "parcerias_qtd": len(parcerias_clean),
            },
            "por_ano": por_ano_list,
            "repasses": repasses_clean,
            "diretas": cgu_diretas,
            "pix_planos": pix_merged,
            "parcerias": parcerias_clean,
            "convenios": convenios_clean,
        },
        "municipal": {
            "total_emendas": len(mun_itens),
            "total_individuais_vereadores": sum(x["total"] for x in mun_por_vereador),
            "por_vereador": mun_por_vereador,
            "itens": mun_itens,
            "portal_execucao_url": "https://sapl.natal.rn.leg.br/materia/pesquisar-materia?tipo=26",
        },
        "estadual": {
            "total_convenios_abertos": 0.0,
            "qtd_convenios_abertos": 0,
            "convenios": [],
            "portal_oficial_url": "https://transparencia.rn.gov.br/emendas-estado",
            "dados_abertos_url": "https://transparencia.rn.gov.br/emendas-parlamentares",
        },
    }

    emendas_resumo_home = {
        "total_federal_2025_2026": round(total_25_26, 2),
        "total_federal_historico": round(total_geral, 2),
        "qtd_repasses_2025_2026": qtd_25_26,
        "qtd_pix_2025_2026": len(pix_25_26),
        "total_pix_2025_2026": pix_total_25_26,
        "qtd_parcerias": len(parcerias_clean),
        "qtd_municipais_impositivas": len(mun_itens),
        "top_autores_federais_2025_2026": top_autores_25_26[:5],
        "top_areas_2025_2026": top_areas_25_26[:4],
    }

    return emendas_out, emendas_resumo_home, emendas_mun_by_parl


def process_gastos_natal(vereadores_out: list, now_iso: str):
    """Consolida Cota Parlamentar (Verbas Indenizatórias) 2025-2026 da CMNat nota por nota."""
    v25 = load_transp_raw("verbas_2025.json")
    v26 = load_transp_raw("verbas_2026.json")
    all_notas = v25 + v26
    if not all_notas:
        return None, None, None, {}

    ver_by_norm = {norm(v["nome"]): v for v in vereadores_out}
    ver_by_full = {norm(v["nome_completo"]): v for v in vereadores_out}

    def match_vereador(nome_cmnat: str):
        nv = norm(nome_cmnat)
        if nv in ver_by_norm:
            return ver_by_norm[nv]
        if nv in ver_by_full:
            return ver_by_full[nv]
        for k, v in ver_by_norm.items():
            if nv in k or k in nv:
                return v
        return None

    cat_tot_geral = defaultdict(lambda: {"total": 0.0, "qtd": 0})
    ano_tot = {
        "2025": {"total": 0.0, "qtd_notas": 0, "cats": defaultdict(lambda: {"total": 0.0, "qtd": 0})},
        "2026": {"total": 0.0, "qtd_notas": 0, "cats": defaultdict(lambda: {"total": 0.0, "qtd": 0})},
    }
    mes_global = defaultdict(lambda: {"ym": "", "ano": 0, "mes": 0, "total": 0.0, "qtd_notas": 0})

    parl_buckets = {}
    for v in vereadores_out:
        parl_buckets[v["id"]] = {
            "vereador": v,
            "total": 0.0,
            "total_2025": 0.0,
            "total_2026": 0.0,
            "qtd_notas": 0,
            "cats": defaultdict(lambda: {"total": 0.0, "qtd": 0}),
            "mensal": defaultdict(lambda: {"ym": "", "ano": 0, "mes": 0, "total": 0.0, "qtd_notas": 0, "cats": defaultdict(float)}),
            "fornecedores": defaultdict(lambda: {"fornecedor": "", "cnpj_cpf": "", "total": 0.0, "qtd": 0}),
            "notas": [],
        }

    total_geral = 0.0
    total_notas_validas = 0
    for n in all_notas:
        v = match_vereador(n.get("vereador_nome") or "")
        if not v:
            continue
        pid = v["id"]
        ano = int(n.get("ano") or 0)
        mes = int(n.get("mes") or 0)
        ym = f"{ano:04d}-{mes:02d}"
        val = round(float(n.get("valor_ressarcido") or n.get("valor_nota") or 0.0), 2)
        if val <= 0:
            continue
        tipo = (n.get("tipo_despesa") or "Outras despesas").strip()
        forn = (n.get("fornecedor") or "Não informado").strip()
        cnpj = (n.get("cnpj_cpf") or "").strip()

        total_geral += val
        total_notas_validas += 1
        cat_tot_geral[tipo]["total"] += val
        cat_tot_geral[tipo]["qtd"] += 1

        ano_k = str(ano)
        if ano_k in ano_tot:
            ano_tot[ano_k]["total"] += val
            ano_tot[ano_k]["qtd_notas"] += 1
            ano_tot[ano_k]["cats"][tipo]["total"] += val
            ano_tot[ano_k]["cats"][tipo]["qtd"] += 1

        mg = mes_global[ym]
        mg["ym"] = ym
        mg["ano"] = ano
        mg["mes"] = mes
        mg["total"] += val
        mg["qtd_notas"] += 1

        pb = parl_buckets[pid]
        pb["total"] += val
        if ano == 2025:
            pb["total_2025"] += val
        elif ano == 2026:
            pb["total_2026"] += val
        pb["qtd_notas"] += 1
        pb["cats"][tipo]["total"] += val
        pb["cats"][tipo]["qtd"] += 1

        pm = pb["mensal"][ym]
        pm["ym"] = ym
        pm["ano"] = ano
        pm["mes"] = mes
        pm["total"] += val
        pm["qtd_notas"] += 1
        pm["cats"][tipo] += val

        fkey = cnpj or norm(forn)
        pf = pb["fornecedores"][fkey]
        pf["fornecedor"] = forn
        pf["cnpj_cpf"] = cnpj
        pf["total"] += val
        pf["qtd"] += 1

        pb["notas"].append({
            "ano": ano,
            "mes": mes,
            "ym": ym,
            "data": n.get("data") or "",
            "fundamento_legal": (n.get("fundamento_legal") or "").strip(),
            "tipo_despesa": tipo,
            "fornecedor": forn,
            "cnpj_cpf": cnpj,
            "numero_nota": (n.get("numero_nota") or "").strip(),
            "valor_nota": round(float(n.get("valor_nota") or val), 2),
            "valor_ressarcido": val,
        })

    # Ranking geral e de ativos
    ranking_raw = [b for b in parl_buckets.values() if b["qtd_notas"] > 0]
    ranking_raw.sort(key=lambda b: (-b["total"], b["vereador"]["nome"]))

    pos_ativos_map = {}
    idx_at = 0
    for b in ranking_raw:
        if b["vereador"]["ativo"]:
            idx_at += 1
            pos_ativos_map[b["vereador"]["id"]] = idx_at

    ranking_out = []
    detalhes_out = {}
    gastos_by_parl = {}

    for pos_geral, b in enumerate(ranking_raw, start=1):
        v = b["vereador"]
        pid = v["id"]
        pos_at = pos_ativos_map.get(pid)
        meses_cnt = len(b["mensal"])
        media_mensal = round(b["total"] / meses_cnt, 2) if meses_cnt else 0.0

        cats_sorted = sorted(
            [{"categoria": k, "total": round(val["total"], 2), "qtd": val["qtd"]} for k, val in b["cats"].items()],
            key=lambda x: -x["total"],
        )
        top_cat = cats_sorted[0]["categoria"] if cats_sorted else ""

        mensal_sorted = sorted(
            [
                {
                    "ym": m["ym"],
                    "ano": m["ano"],
                    "mes": m["mes"],
                    "total": round(m["total"], 2),
                    "qtd_notas": m["qtd_notas"],
                    "por_categoria": sorted(
                        [{"categoria": ck, "total": round(cv, 2)} for ck, cv in m["cats"].items()],
                        key=lambda x: -x["total"],
                    ),
                }
                for m in b["mensal"].values()
            ],
            key=lambda x: x["ym"],
            reverse=True,
        )

        forn_sorted = sorted(
            [
                {
                    "fornecedor": f["fornecedor"],
                    "cnpj_cpf": f["cnpj_cpf"],
                    "total": round(f["total"], 2),
                    "qtd": f["qtd"],
                }
                for f in b["fornecedores"].values()
            ],
            key=lambda x: -x["total"],
        )

        b["notas"].sort(key=lambda x: (x["ym"], x["data"], x["valor_ressarcido"]), reverse=True)

        ranking_out.append({
            "id": pid,
            "nome": v["nome"],
            "partido": v["partido"],
            "foto": v["foto"],
            "ativo": v["ativo"],
            "total_geral": round(b["total"], 2),
            "total_2025": round(b["total_2025"], 2),
            "total_2026": round(b["total_2026"], 2),
            "qtd_notas": b["qtd_notas"],
            "meses_com_dados": meses_cnt,
            "media_mensal": media_mensal,
            "posicao_geral": pos_geral,
            "posicao_ativos": pos_at,
            "top_categoria": top_cat,
            "por_categoria": cats_sorted[:6],
        })

        detalhes_out[str(pid)] = {
            "id": pid,
            "nome": v["nome"],
            "url_transparencia": "https://www.cmnat.rn.gov.br/verbas-2026",
            "total_geral": round(b["total"], 2),
            "total_2025": round(b["total_2025"], 2),
            "total_2026": round(b["total_2026"], 2),
            "qtd_notas": b["qtd_notas"],
            "meses_com_dados": meses_cnt,
            "media_mensal": media_mensal,
            "posicao_geral": pos_geral,
            "posicao_ativos": pos_at,
            "por_categoria": cats_sorted,
            "mensal": mensal_sorted,
            "top_fornecedores": forn_sorted[:20],
            "notas": b["notas"],
        }

        gastos_by_parl[pid] = {
            "total_geral": round(b["total"], 2),
            "total_2025": round(b["total_2025"], 2),
            "total_2026": round(b["total_2026"], 2),
            "qtd_notas": b["qtd_notas"],
            "meses_com_dados": meses_cnt,
            "media_mensal": media_mensal,
            "posicao_ativos": pos_at,
        }

    cats_global_sorted = sorted(
        [{"categoria": k, "total": round(val["total"], 2), "qtd": val["qtd"]} for k, val in cat_tot_geral.items()],
        key=lambda x: -x["total"],
    )
    meses_global_sorted = sorted(
        [
            {"ym": m["ym"], "ano": m["ano"], "mes": m["mes"], "total": round(m["total"], 2), "qtd_notas": m["qtd_notas"]}
            for m in mes_global.values()
        ],
        key=lambda x: x["ym"],
    )

    gastos_out = {
        "periodo": "2025–2026",
        "atualizado_em": now_iso,
        "fonte_oficial": "https://www.cmnat.rn.gov.br/verbas-2026",
        "fonte_2025": "https://www.cmnat.rn.gov.br/verbas-2025",
        "folha_disponivel": False,
        "nota_escopo": (
            "Os valores correspondem 100% à Cota Parlamentar (Verba Indenizatória) ressarcida a cada vereador "
            "nota por nota, coletada diretamente do portal oficial da Câmara Municipal de Natal. "
            "A folha nominal de salários e a lista nominal de assessores por gabinete não estão disponíveis em API aberta na CMNat."
        ),
        "totais_gerais": {
            "total_geral": round(total_geral, 2),
            "total_2025": round(ano_tot["2025"]["total"], 2),
            "total_2026": round(ano_tot["2026"]["total"], 2),
            "qtd_notas": total_notas_validas,
            "qtd_notas_2025": ano_tot["2025"]["qtd_notas"],
            "qtd_notas_2026": ano_tot["2026"]["qtd_notas"],
            "qtd_vereadores": len(ranking_out),
        },
        "por_categoria": cats_global_sorted,
        "mensal": meses_global_sorted,
        "ranking": ranking_out,
    }

    ativos_rank = [r for r in ranking_out if r["ativo"]]
    menor_ativo = min(ativos_rank, key=lambda x: x["total_geral"]) if ativos_rank else None
    gastos_resumo_home = {
        "fonte_oficial": "https://www.cmnat.rn.gov.br/verbas-2026",
        "total_geral": round(total_geral, 2),
        "total_2025": round(ano_tot["2025"]["total"], 2),
        "total_2026": round(ano_tot["2026"]["total"], 2),
        "qtd_notas": total_notas_validas,
        "top_categorias": cats_global_sorted[:5],
        "top_gastadores": [
            {
                "id": r["id"],
                "nome": r["nome"],
                "partido": r["partido"],
                "foto": r["foto"],
                "total_geral": r["total_geral"],
                "qtd_notas": r["qtd_notas"],
                "media_mensal": r["media_mensal"],
            }
            for r in ativos_rank[:5]
        ],
        "menor_gasto_ativo": (
            {
                "id": menor_ativo["id"],
                "nome": menor_ativo["nome"],
                "partido": menor_ativo["partido"],
                "total_geral": menor_ativo["total_geral"],
            }
            if menor_ativo
            else None
        ),
    }

    return gastos_out, detalhes_out, gastos_resumo_home, gastos_by_parl


def main():
    now_iso = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    print("=== Processando dados oficiais da 20ª Legislatura (Natal-RN) ===", flush=True)

    parlamentares_raw = {x["id"]: x for x in load_raw("parlamentares.json")}
    mandatos = load_raw("mandatos.json")
    filiacoes = load_raw("filiacoes.json")
    partidos = {x["id"]: x for x in load_raw("partidos.json")}
    mesa_diretora = load_raw("mesa_diretora.json")
    composicao_mesa = load_raw("composicao_mesa.json")
    autores_raw = {x["id"]: x for x in load_raw("autores.json")}
    tipos_materia = {x["id"]: x for x in load_raw("tipos_materia.json")}
    tipos_sessao = {x["id"]: x for x in load_raw("tipos_sessao.json")}
    tipos_res_vot = {x["id"]: x for x in load_raw("tipos_resultado_votacao.json")}
    tipos_just = {x["id"]: x for x in load_raw("tipos_justificativa.json")}
    comissoes_raw = {x["id"]: x for x in load_raw("comissoes.json")}
    composicoes_com = load_raw("composicoes_comissao.json")
    participacoes_com = load_raw("participacoes_comissao.json")
    sessoes_all = load_raw("sessoes_plenarias.json")
    justificativas_all = load_raw("justificativas_ausencia.json")
    pres_sessao_raw = load_raw("presencas_sessao_leg20.json")
    pres_od_raw = load_raw("presencas_ordem_dia_leg20.json")
    ordem_dia_raw = load_raw("ordem_dia_2025_2026.json")
    reg_vot_raw = load_raw("registros_votacao_2025_2026.json")
    votos_nominais_raw = load_raw("votos_parlamentares_todos.json", optional=True)
    tipos_expediente = {x["id"]: x for x in load_raw("tipos_expediente.json", optional=True)}
    exp_sess_raw = load_raw("expediente_sessao_leg20.json", optional=True)
    exp_mat_raw = load_raw("expediente_materia_2025_2026.json", optional=True)
    mat_ref_raw = load_raw("materias_referenciadas.json", optional=True)
    mat_2025 = load_raw("materias_2025.json")
    mat_2026 = load_raw("materias_2026.json")

    mandatos_leg20 = [m for m in mandatos if m["legislatura"] == 5]
    parl_ids_leg20 = sorted(set(m["parlamentar"] for m in mandatos_leg20))
    parl_leg20_objs = [parlamentares_raw[pid] for pid in parl_ids_leg20 if pid in parlamentares_raw]
    aliases = build_councilor_aliases(parl_leg20_objs)

    fil_by_parl = defaultdict(list)
    for f in filiacoes:
        fil_by_parl[f["parlamentar"]].append(f)

    def get_partido(pid):
        fs = sorted(fil_by_parl.get(pid, []), key=lambda x: x.get("data") or "", reverse=True)
        if not fs:
            return {"sigla": "Sem partido", "nome": "Sem partido"}
        p = partidos.get(fs[0]["partido"], {})
        return {"sigla": p.get("sigla", "—"), "nome": p.get("nome", "—")}

    mesas_leg20_ids = {m["id"] for m in mesa_diretora if "20ª" in (m.get("__str__") or "")}
    cargo_mesa_by_parl = {}
    for cm in composicao_mesa:
        if cm.get("mesa_diretora") in mesas_leg20_ids:
            s = cm.get("__str__") or ""
            cargo = s.split(" - ")[0].strip() if " - " in s else "Membro da Mesa"
            cargo_mesa_by_parl[cm["parlamentar"]] = cargo

    comp_atual_ids = {
        c["id"]: c for c in composicoes_com
        if "2025" in (c.get("__str__") or "") or "2026" in (c.get("__str__") or "")
    }
    comissoes_by_parl = defaultdict(list)
    seen_com_parl = set()
    for part in participacoes_com:
        cid = part.get("composicao")
        if cid not in comp_atual_ids:
            continue
        comp_obj = comp_atual_ids[cid]
        com_obj = comissoes_raw.get(comp_obj.get("comissao"), {})
        pid = part.get("parlamentar")
        key = (pid, com_obj.get("sigla"))
        if key in seen_com_parl:
            continue
        seen_com_parl.add(key)
        s = part.get("__str__") or ""
        cargo = s.split(" - ")[-1].strip() if " - " in s else ("Titular" if part.get("titular") else "Suplente")
        comissoes_by_parl[pid].append({
            "sigla": com_obj.get("sigla", ""),
            "nome": com_obj.get("nome", ""),
            "cargo": cargo,
            "titular": bool(part.get("titular")),
        })

    autor_to_parl = {}
    parl_to_autor = {}
    for aid, a in autores_raw.items():
        if a.get("tipo") == 1 and a.get("object_id"):
            autor_to_parl[aid] = a["object_id"]
            parl_to_autor[a["object_id"]] = aid

    # Sessões plenárias da 20ª Legislatura
    sessoes_leg20 = [s for s in sessoes_all if s.get("legislatura") == 5]
    sessoes_leg20.sort(key=lambda s: (s.get("data_inicio") or "", s["id"]), reverse=True)
    sessao_map = {s["id"]: s for s in sessoes_leg20}

    ps_by_sess = defaultdict(set)
    for p in pres_sessao_raw:
        if p["sessao_plenaria"] in sessao_map:
            ps_by_sess[p["sessao_plenaria"]].add(p["parlamentar"])

    pod_by_sess = defaultdict(set)
    for p in pres_od_raw:
        if p["sessao_plenaria"] in sessao_map:
            pod_by_sess[p["sessao_plenaria"]].add(p["parlamentar"])

    just_by_sess = defaultdict(list)
    just_by_parl = defaultdict(list)
    seen_just_pair = set()
    for j in justificativas_all:
        sid = j.get("sessao_plenaria")
        pid = j.get("parlamentar")
        if sid in sessao_map:
            # Deduplica múltiplos registros para o mesmo parlamentar na mesma sessão (alinha com Relatório Oficial SAPL)
            if (sid, pid) in seen_just_pair:
                continue
            seen_just_pair.add((sid, pid))
            t_desc = tipos_just.get(j.get("tipo_ausencia"), {}).get("descricao", "Justificativa registrada")
            item = {
                "parlamentar_id": pid,
                "sessao_id": sid,
                "data": j.get("data") or sessao_map[sid].get("data_inicio"),
                "tipo": t_desc,
                "observacao": (j.get("observacao") or "").strip(),
            }
            just_by_sess[sid].append(item)
            just_by_parl[pid].append(item)

    # Matérias (2025 + 2026) + matérias de anos anteriores referenciadas em pautas/votações
    todas_mat = mat_2025 + mat_2026
    mat_by_id = {m["id"]: m for m in mat_ref_raw}
    for m in todas_mat:
        mat_by_id[m["id"]] = m

    # Indexa registros de votação por item da Ordem do Dia
    rv_by_ordem = {}
    for rv in reg_vot_raw:
        oid = rv.get("ordem")
        if oid is not None:
            rv_by_ordem[oid] = rv

    def _build_pauta_item(raw_item: dict, is_ordem_dia: bool) -> dict:
        mid = raw_item.get("materia")
        mat = mat_by_id.get(mid)
        if mat:
            t_info = tipos_materia.get(mat["tipo"], {})
            m_sigla = t_info.get("sigla", "")
            m_titulo = mat["__str__"]
            m_ementa = re.sub(r"\s+", " ", (mat.get("ementa") or "").strip())
            m_autores_ids = [autor_to_parl[a] for a in (mat.get("autores") or []) if a in autor_to_parl]
            m_autores_nomes = [autores_raw[a]["nome"] for a in (mat.get("autores") or []) if a in autores_raw]
            m_pdf = https_url(mat.get("texto_original"))
        else:
            s_str = raw_item.get("__str__") or ""
            m_match = re.search(r"-\s+(.+?)\s+em\s+\d+ª", s_str)
            m_titulo = m_match.group(1).strip() if m_match else (s_str or f"Matéria #{mid}")
            m_sigla = "PL" if "Projeto de Lei" in m_titulo else ("PLC" if "Complementar" in m_titulo else "MAT")
            m_ementa = (raw_item.get("observacao") or "").strip()
            m_autores_ids = []
            m_autores_nomes = []
            m_pdf = None

        rv = rv_by_ordem.get(raw_item["id"]) if is_ordem_dia else None
        res_nome = None
        if rv:
            res_nome = tipos_res_vot.get(rv.get("tipo_resultado_votacao"), {}).get("nome", "Registrada")
        elif (raw_item.get("resultado") or "").strip():
            res_nome = (raw_item.get("resultado") or "").strip()

        return {
            "id": raw_item["id"],
            "numero_ordem": raw_item.get("numero_ordem") or 0,
            "sub_numero_ordem": raw_item.get("sub_numero_ordem") or 0,
            "materia_id": mid,
            "titulo": m_titulo,
            "sigla": m_sigla,
            "ementa": m_ementa,
            "autores_nomes": m_autores_nomes,
            "autores_parl_ids": m_autores_ids,
            "turno": raw_item.get("turno"),
            "tipo_votacao": "Simbólica" if raw_item.get("tipo_votacao") == 1 else "Nominal",
            "observacao": (raw_item.get("observacao") or "").strip(),
            "votado": rv is not None,
            "resultado": res_nome,
            "pdf": m_pdf,
            "url_sapl": f"{SAPL_BASE}/materia/{mid}",
        }

    pauta_od_by_sess = defaultdict(list)
    for o in ordem_dia_raw:
        sid = o.get("sessao_plenaria")
        if sid in sessao_map:
            pauta_od_by_sess[sid].append(_build_pauta_item(o, True))
    for sid in pauta_od_by_sess:
        pauta_od_by_sess[sid].sort(key=lambda x: (x["numero_ordem"], x["sub_numero_ordem"], x["id"]))

    pauta_exp_by_sess = defaultdict(list)
    for em in exp_mat_raw:
        sid = em.get("sessao_plenaria")
        if sid in sessao_map:
            pauta_exp_by_sess[sid].append(_build_pauta_item(em, False))
    for sid in pauta_exp_by_sess:
        pauta_exp_by_sess[sid].sort(key=lambda x: (x["numero_ordem"], x["sub_numero_ordem"], x["id"]))

    exp_textos_by_sess = defaultdict(list)
    for es in exp_sess_raw:
        sid = es.get("sessao_plenaria")
        if sid not in sessao_map:
            continue
        conteudo = clean_rich_text(es.get("conteudo") or "")
        if not conteudo:
            continue
        t_info = tipos_expediente.get(es.get("tipo"), {})
        exp_textos_by_sess[sid].append({
            "ordenacao": t_info.get("ordenacao") or 99,
            "tipo": t_info.get("nome") or "Expediente",
            "conteudo": conteudo,
        })
    for sid in exp_textos_by_sess:
        exp_textos_by_sess[sid].sort(key=lambda x: x["ordenacao"])
        exp_textos_by_sess[sid] = [{"tipo": x["tipo"], "conteudo": x["conteudo"]} for x in exp_textos_by_sess[sid]]

    today_iso = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    sessoes_out = []
    ord_sids_validas = []
    for s in sessoes_leg20:
        sid = s["id"]
        ps_list = sorted(ps_by_sess.get(sid, set()))
        pod_list = sorted(pod_by_sess.get(sid, set()))
        tipo_nome = tipos_sessao.get(s["tipo"], {}).get("nome", "Sessão")
        tem_presenca = len(ps_list) > 0 or len(pod_list) > 0
        if s["tipo"] == 1 and tem_presenca:
            ord_sids_validas.append(sid)

        data_inicio = s.get("data_inicio")
        data_fim = s.get("data_fim")
        hora_inicio = (s.get("hora_inicio") or "").strip()
        hora_fim = (s.get("hora_fim") or "").strip()
        iniciada = s.get("iniciada")
        finalizada = s.get("finalizada")
        publicar_pauta = bool(s.get("publicar_pauta"))
        ata_pdf = https_url(s.get("upload_ata"))
        pauta_pdf = https_url(s.get("upload_pauta"))
        anexo_pdf = https_url(s.get("upload_anexo"))
        url_video = (s.get("url_video") or "").strip() or None
        url_audio = (s.get("url_audio") or "").strip() or None
        tema_solene = re.sub(r"\s+", " ", (s.get("tema_solene") or "").strip()) or None

        pauta_od_list = pauta_od_by_sess.get(sid, [])
        tem_votacao = any(x.get("votado") for x in pauta_od_list)

        # Em Natal, várias sessões passadas já realizadas ficam com finalizada=False no SAPL.
        # Só marcamos "agendada" para datas futuras (>= hoje) sem presença/votação/ata,
        # e "em_andamento" apenas no dia de hoje quando iniciada e ainda não finalizada.
        if data_inicio and data_inicio > today_iso and not tem_presenca and not tem_votacao and not ata_pdf:
            status = "agendada"
        elif iniciada is False and finalizada is False and not tem_presenca and not tem_votacao and not ata_pdf:
            status = "agendada" if (data_inicio and data_inicio >= today_iso) else "nao_iniciada"
        elif data_inicio == today_iso and iniciada is True and finalizada is False:
            status = "em_andamento"
        else:
            status = "realizada"

        sessoes_out.append({
            "id": sid,
            "numero": s["numero"],
            "tipo": tipo_nome,
            "titulo": s["__str__"],
            "data": data_inicio,
            "data_fim": data_fim,
            "hora_inicio": hora_inicio,
            "hora_fim": hora_fim,
            "iniciada": iniciada,
            "finalizada": finalizada,
            "publicar_pauta": publicar_pauta,
            "status": status,
            "tema_solene": tema_solene,
            "presentes_sessao": ps_list,
            "presentes_ordem_dia": pod_list,
            "justificativas": just_by_sess.get(sid, []),
            "pauta_ordem_dia": pauta_od_list,
            "pauta_expediente": pauta_exp_by_sess.get(sid, []),
            "expediente_textos": exp_textos_by_sess.get(sid, []),
            "ata_pdf": ata_pdf,
            "pauta_pdf": pauta_pdf,
            "anexo_pdf": anexo_pdf,
            "url_video": url_video,
            "url_audio": url_audio,
            "url_sapl": f"{SAPL_BASE}/sessao/{sid}",
        })

    # Indexa eventuais votos nominais por votação (caso o SAPL passe a registrar)
    votos_nominais_by_vot = defaultdict(list)
    for vp in votos_nominais_raw:
        vid = vp.get("votacao")
        if vid is not None:
            votos_nominais_by_vot[vid].append(vp)

    # Ordem do dia + Votações
    od_map = {o["id"]: o for o in ordem_dia_raw}
    votacoes_por_materia = defaultdict(list)
    votacoes_out = []
    voto_contrario_count = Counter()
    abstencao_count = Counter()
    presenca_votacao_count = Counter()

    reg_vot_sorted = sorted(reg_vot_raw, key=lambda r: (r.get("data_hora") or "", r["id"]), reverse=True)
    for rv in reg_vot_sorted:
        oid = rv.get("ordem")
        od = od_map.get(oid)
        if not od:
            continue
        sid = od.get("sessao_plenaria")
        sess = sessao_map.get(sid)
        if not sess:
            continue
        mid = rv.get("materia")
        mat = mat_by_id.get(mid)
        if mat:
            t_info = tipos_materia.get(mat["tipo"], {})
            m_sigla = t_info.get("sigla", "")
            m_titulo = mat["__str__"]
            m_ementa = (mat.get("ementa") or "").strip()
            m_autores_ids = [autor_to_parl[a] for a in (mat.get("autores") or []) if a in autor_to_parl]
            m_autores_nomes = [autores_raw[a]["nome"] for a in (mat.get("autores") or []) if a in autores_raw]
            m_pdf = https_url(mat.get("texto_original"))
        else:
            s_str = od.get("__str__") or rv.get("__str__") or ""
            m_match = re.search(r"-\s+(.+?)\s+em\s+\d+ª", s_str)
            m_titulo = m_match.group(1).strip() if m_match else f"Matéria #{mid}"
            m_sigla = "PL" if "Projeto de Lei" in m_titulo else ("PLC" if "Complementar" in m_titulo else "MAT")
            m_ementa = (od.get("observacao") or "").strip()
            m_autores_ids = []
            m_autores_nomes = []
            m_pdf = None

        presentes_od = pod_by_sess.get(sid, set())
        sim = rv.get("numero_votos_sim") or 0
        nao = rv.get("numero_votos_nao") or 0
        abst = rv.get("numero_abstencoes") or 0
        obs = (rv.get("observacao") or "").strip()
        res_info = tipos_res_vot.get(rv.get("tipo_resultado_votacao"), {})
        res_nome = res_info.get("nome", "Registrada")
        res_nat = res_info.get("natureza", "")

        nom_rows = votos_nominais_by_vot.get(rv["id"], [])
        votos_sim_ids = []
        contrarios_ids = []
        abstencoes_ids = []
        if nom_rows:
            for vp in nom_rows:
                pid = vp.get("parlamentar")
                if not pid:
                    continue
                v_norm = norm(vp.get("voto") or "")
                if v_norm == "sim":
                    if pid not in votos_sim_ids:
                        votos_sim_ids.append(pid)
                elif v_norm == "nao":
                    if pid not in contrarios_ids:
                        contrarios_ids.append(pid)
                elif "abstenc" in v_norm:
                    if pid not in abstencoes_ids:
                        abstencoes_ids.append(pid)
            votos_sim_ids.sort()
            contrarios_ids.sort()
            abstencoes_ids.sort()
        else:
            contrarios_ids, abstencoes_ids = parse_observacao_votos(obs, nao, abst, aliases, presentes_od)

        for pid in contrarios_ids:
            voto_contrario_count[pid] += 1
        for pid in abstencoes_ids:
            abstencao_count[pid] += 1
        presentes_efetivos = presentes_od | set(votos_sim_ids) | set(contrarios_ids) | set(abstencoes_ids)
        for pid in presentes_efetivos:
            presenca_votacao_count[pid] += 1

        tema = detect_tema(m_ementa or m_titulo, m_sigla)
        data_vot = (rv.get("data_hora") or sess.get("data_inicio") or "")[:10]

        v_obj = {
            "id": rv["id"],
            "data": data_vot,
            "sessao_id": sid,
            "sessao_titulo": sess["__str__"],
            "ata_pdf": https_url(sess.get("upload_ata")),
            "materia_id": mid,
            "materia_titulo": m_titulo,
            "materia_sigla": m_sigla,
            "materia_ementa": m_ementa,
            "materia_autores": m_autores_nomes,
            "materia_autores_parl_ids": m_autores_ids,
            "materia_url_sapl": f"https://sapl.natal.rn.leg.br/materia/{mid}",
            "materia_pdf": m_pdf,
            "movimento": (od.get("observacao") or "").strip(),
            "tipo_votacao": "Simbólica" if od.get("tipo_votacao") == 1 else "Nominal",
            "resultado": res_nome,
            "natureza": res_nat,
            "sim": sim,
            "nao": nao,
            "abstencoes": abst,
            "observacao": obs,
            "votos_sim_ids": votos_sim_ids,
            "votos_contrarios_ids": contrarios_ids,
            "abstencoes_ids": abstencoes_ids,
            "presentes_ordem_dia_ids": sorted(presentes_efetivos),
            "divergente": (nao > 0 or abst > 0),
            "tema": tema,
        }
        votacoes_out.append(v_obj)
        votacoes_por_materia[mid].append({
            "votacao_id": rv["id"],
            "data": data_vot,
            "resultado": res_nome,
            "sim": sim,
            "nao": nao,
            "abstencoes": abst,
            "observacao": obs,
        })

    # Classifica TODAS as 16.891 matérias nos 5 grupos oficiais
    EMENDA_SIGLAS = {"EMEMD", "EMPPA", "EImp", "EMDF", "EMDA", "EMSU", "EMDS"}
    PROJETO_SIGLAS_RAW = {"PL", "PLC", "PDL", "PR", "PELO", "PLSUB"}

    grupos_items = {g["slug"]: [] for g in GRUPOS_DEFINICAO}
    grupos_totais = Counter()

    prod_parl = defaultdict(lambda: {
        "total": 0,
        "grupos": {g["slug"]: 0 for g in GRUPOS_DEFINICAO},
        "projetos_lei": 0,
        "requerimentos": 0,
        "emendas": 0,
        "pareceres": 0,
        "mocoes_indicacoes": 0,
        "outros": 0,
        "por_ano": {"2025": 0, "2026": 0},
        "temas": Counter(),
        "bairros": Counter(),
    })

    bairro_counts = Counter()
    bairro_temas = defaultdict(Counter)
    bairro_parl = defaultdict(Counter)
    rua_counter = Counter()
    rua_info = defaultdict(lambda: {"bairros": Counter(), "temas": Counter(), "parlamentares": set(), "datas": [], "exemplos": []})
    rua_tipo_buckets = defaultdict(list)
    tema_counts_all = Counter()

    todas_mat.sort(key=lambda m: (m.get("data_apresentacao") or "", m["id"]), reverse=True)
    for m in todas_mat:
        t_info = tipos_materia.get(m["tipo"], {})
        sigla = t_info.get("sigla", "OUT")
        tipo_desc = t_info.get("descricao", "Documento")
        ementa = re.sub(r"\s+", " ", (m.get("ementa") or "").strip())
        ano_str = str(m.get("ano") or "")
        autores_ids = m.get("autores") or []
        parl_autores = [autor_to_parl[a] for a in autores_ids if a in autor_to_parl]
        nomes_autores = [autores_raw[a]["nome"] for a in autores_ids if a in autores_raw]

        grupo = classificar_grupo(sigla, ementa)
        tema = detect_tema(ementa, sigla)
        bairro = detect_bairro(ementa)
        rua = detect_rua(ementa) if grupo in ("melhorias_bairros", "perguntas_cobrancas") else None
        tipo_ped_slug, tipo_ped_label = detect_tipo_pedido(ementa) if grupo == "melhorias_bairros" else (None, None)

        grupos_totais[grupo] += 1
        tema_counts_all[tema] += 1

        for pid in parl_autores:
            st = prod_parl[pid]
            st["total"] += 1
            st["grupos"][grupo] += 1
            if ano_str in st["por_ano"]:
                st["por_ano"][ano_str] += 1
            if sigla in PROJETO_SIGLAS_RAW:
                st["projetos_lei"] += 1
            elif sigla == "REQ":
                st["requerimentos"] += 1
            elif sigla in EMENDA_SIGLAS:
                st["emendas"] += 1
            elif sigla == "PRC":
                st["pareceres"] += 1
            elif sigla in ("Moção", "ID"):
                st["mocoes_indicacoes"] += 1
            else:
                st["outros"] += 1
            st["temas"][tema] += 1
            if bairro:
                st["bairros"][bairro] += 1

        if grupo == "melhorias_bairros":
            if bairro:
                bairro_counts[bairro] += 1
                bairro_temas[bairro][tema] += 1
                for pid in parl_autores:
                    bairro_parl[bairro][pid] += 1
            if rua:
                r_key = norm(rua)
                rua_counter[r_key] += 1
                ri = rua_info[r_key]
                if "display" not in ri:
                    ri["display"] = rua
                if bairro:
                    ri["bairros"][bairro] += 1
                ri["temas"][tema] += 1
                for pid in parl_autores:
                    ri["parlamentares"].add(pid)
                if m.get("data_apresentacao"):
                    ri["datas"].append(m["data_apresentacao"])
                if len(ri["exemplos"]) < 4:
                    ri["exemplos"].append({
                        "id": m["id"],
                        "titulo": m["__str__"],
                        "data": m.get("data_apresentacao"),
                        "ementa": ementa[:220],
                        "autor": nomes_autores[0] if nomes_autores else "",
                    })
                # Cruzamento: mesma rua + mesmo tipo de pedido
                first_pid = parl_autores[0] if parl_autores else None
                rua_tipo_buckets[(r_key, tipo_ped_slug)].append({
                    "id": m["id"],
                    "titulo": m["__str__"],
                    "data": m.get("data_apresentacao"),
                    "rua_raw": rua,
                    "bairro": bairro,
                    "tipo_label": tipo_ped_label,
                    "autor_id": first_pid,
                    "autor_nome": parlamentares_raw[first_pid]["nome_parlamentar"] if (first_pid and first_pid in parlamentares_raw) else (nomes_autores[0] if nomes_autores else "Não informado"),
                    "autor_partido": get_partido(first_pid)["sigla"] if first_pid else "",
                    "ementa": ementa,
                    "pdf": https_url(m.get("texto_original")),
                    "url_sapl": f"https://sapl.natal.rn.leg.br/materia/{m['id']}",
                })

        vots = votacoes_por_materia.get(m["id"], [])
        if vots:
            ult_res = vots[0]["resultado"]
            res_low = norm(ult_res)
            if "aprovad" in res_low or "derrubado" in res_low:
                situacao = "aprovado"
            elif "veto mantido" in res_low or "rejeitad" in res_low:
                situacao = "rejeitado_vetado"
            else:
                situacao = "tramitacao" if m.get("em_tramitacao") else "concluido"
        else:
            situacao = "tramitacao" if m.get("em_tramitacao") else "concluido"

        item_out = {
            "id": m["id"],
            "grupo": grupo,
            "sigla": sigla,
            "tipo": tipo_desc,
            "numero": m["numero"],
            "ano": m["ano"],
            "titulo": m["__str__"],
            "data": m.get("data_apresentacao"),
            "ementa": ementa,
            "autores_nomes": nomes_autores,
            "autores_parl_ids": parl_autores,
            "tema": tema,
            "bairro": bairro,
            "rua": rua,
            "tipo_pedido_slug": tipo_ped_slug,
            "tipo_pedido_label": tipo_ped_label,
            "em_tramitacao": bool(m.get("em_tramitacao")),
            "situacao": situacao,
            "ultima_votacao": vots[0] if vots else None,
            "pdf": https_url(m.get("texto_original")),
            "url_sapl": f"https://sapl.natal.rn.leg.br/materia/{m['id']}",
        }
        grupos_items[grupo].append(item_out)

    # Perfis dos vereadores (denominadores alinhados 100% com o Relatório Oficial do SAPL)
    total_ord_validas = len(ord_sids_validas)
    ord_sids_set = set(ord_sids_validas)
    ord_sids_com_od = [sid for sid in ord_sids_validas if len(pod_by_sess.get(sid, set())) > 0]
    total_ord_od = len(ord_sids_com_od)
    ord_por_mes = defaultdict(list)
    for s in sessoes_leg20:
        if s["id"] in ord_sids_set and s.get("data_inicio"):
            ord_por_mes[s["data_inicio"][:7]].append(s["id"])
    meses_ordenados = sorted(ord_por_mes.keys())
    ord_sess_crono = sorted(
        [s for s in sessoes_leg20 if s["id"] in ord_sids_set],
        key=lambda s: (s.get("data_inicio") or "", s["id"]),
    )

    vereadores_out = []
    for p in parl_leg20_objs:
        pid = p["id"]
        # Ignora o cadastro duplicado vazio de Chagas Catarino (id 37 tem 0 presenças e 0 matérias; id 6 é o real)
        if pid == 37:
            continue
        ativo = bool(p.get("ativo"))
        part = get_partido(pid)

        pres_sess_cnt = sum(1 for sid in ord_sids_validas if pid in ps_by_sess[sid])
        pres_od_cnt = sum(1 for sid in ord_sids_com_od if pid in pod_by_sess[sid])
        pres_qualquer_cnt = sum(1 for sid in ord_sids_validas if (pid in ps_by_sess[sid] or pid in pod_by_sess[sid]))
        # Conta apenas justificativas em sessões ordinárias distintas (bate 100% com Relatório Oficial SAPL)
        just_cnt = len({j["sessao_id"] for j in just_by_parl.get(pid, []) if j["sessao_id"] in ord_sids_set})
        ausencias_cnt = total_ord_validas - pres_qualquer_cnt

        datas_pres = [
            s.get("data_inicio")
            for s in ord_sess_crono
            if s.get("data_inicio") and (pid in ps_by_sess[s["id"]] or pid in pod_by_sess[s["id"]])
        ]
        primeira_presenca = datas_pres[0] if datas_pres else None
        ultima_presenca = datas_pres[-1] if datas_pres else None

        serie_mensal = []
        for mes in meses_ordenados:
            sids_m = ord_por_mes[mes]
            p_m = sum(1 for sid in sids_m if (pid in ps_by_sess[sid] or pid in pod_by_sess[sid]))
            serie_mensal.append({
                "mes": mes,
                "presente": p_m,
                "total": len(sids_m),
                "pct": round(p_m / len(sids_m) * 100, 1) if sids_m else 0,
            })
        meses_sem_presenca = sum(1 for m in serie_mensal if m["presente"] == 0)

        st_prod = prod_parl[pid]
        if not ativo and pres_qualquer_cnt == 0 and st_prod["total"] == 0:
            continue

        taxa_abertura_pct = round(pres_sess_cnt / total_ord_validas * 100, 2) if total_ord_validas else 0
        taxa_ordem_dia_pct = round(pres_od_cnt / total_ord_od * 100, 2) if total_ord_od else 0

        vereadores_out.append({
            "id": pid,
            "autor_id": parl_to_autor.get(pid),
            "nome": p["nome_parlamentar"],
            "nome_completo": p.get("nome_completo") or p["nome_parlamentar"],
            "sexo": p.get("sexo") or "",
            "ativo": ativo,
            "partido": part["sigla"],
            "partido_nome": part["nome"],
            "foto": https_url(p.get("fotografia")),
            "email": (p.get("email") or "").strip(),
            "telefone": (p.get("telefone") or p.get("numero_gab_parlamentar") or "").strip(),
            "site": (p.get("endereco_web") or "").strip(),
            "biografia": clean_bio(p.get("biografia") or ""),
            "cargo_mesa": cargo_mesa_by_parl.get(pid),
            "comissoes": comissoes_by_parl.get(pid, []),
            "url_sapl": f"https://sapl.natal.rn.leg.br/parlamentar/{pid}",
            "presenca": {
                "sessoes_total": total_ord_validas,
                "sessoes_ordem_dia_total": total_ord_od,
                "presente_qualquer": pres_qualquer_cnt,
                "presente_abertura": pres_sess_cnt,
                "presente_ordem_dia": pres_od_cnt,
                "ausencias": ausencias_cnt,
                "justificativas_registradas": just_cnt,
                "taxa_pct": taxa_ordem_dia_pct,
                "taxa_abertura_pct": taxa_abertura_pct,
                "taxa_ordem_dia_pct": taxa_ordem_dia_pct,
                "taxa_uniao_pct": round(pres_qualquer_cnt / total_ord_validas * 100, 2) if total_ord_validas else 0,
                "primeira_presenca": primeira_presenca,
                "ultima_presenca": ultima_presenca,
                "meses_sem_presenca": meses_sem_presenca,
                "mensal": serie_mensal,
            },
            "producao": {
                "total_materias": st_prod["total"],
                "grupos": st_prod["grupos"],
                "projetos_lei": st_prod["grupos"]["propostas_lei"],
                "requerimentos": st_prod["grupos"]["melhorias_bairros"],
                "emendas": st_prod["emendas"],
                "pareceres": st_prod["pareceres"],
                "mocoes_indicacoes": st_prod["mocoes_indicacoes"],
                "outros": st_prod["grupos"]["outros"],
                "por_ano": st_prod["por_ano"],
                "top_temas": [{"slug": sl, "count": c} for sl, c in st_prod["temas"].most_common(5)],
                "top_bairros": [{"bairro": b, "count": c} for b, c in st_prod["bairros"].most_common(6)],
            },
            "votacoes": {
                "presente_ordem_dia_votacoes": presenca_votacao_count[pid],
                "votos_contrarios_declarados": voto_contrario_count[pid],
                "abstencoes_declaradas": abstencao_count[pid],
            },
        })

    vereadores_out.sort(key=lambda v: (not v["ativo"], v["nome"]))

    bairros_resumo = []
    for bairro, cnt in bairro_counts.most_common(36):
        bairros_resumo.append({
            "bairro": bairro,
            "total_pedidos": cnt,
            "top_vereadores": [
                {
                    "id": pid,
                    "nome": parlamentares_raw[pid]["nome_parlamentar"],
                    "partido": get_partido(pid)["sigla"],
                    "count": c,
                }
                for pid, c in bairro_parl[bairro].most_common()
                if pid in parlamentares_raw
            ],
            "top_temas": [{"slug": sl, "count": c} for sl, c in bairro_temas[bairro].most_common()],
        })

    ruas_recorrentes = []
    for r_key, cnt in rua_counter.most_common(30):
        if cnt < 4:
            continue
        ri = rua_info[r_key]
        bairro_princ = ri["bairros"].most_common(1)[0][0] if ri["bairros"] else "Natal"
        tema_princ = ri["temas"].most_common(1)[0][0] if ri["temas"] else "infraestrutura"
        datas = sorted(ri["datas"])
        ruas_recorrentes.append({
            "rua": ri["display"],
            "bairro": bairro_princ,
            "vezes": cnt,
            "tema": tema_princ,
            "vereadores_distintos": len(ri["parlamentares"]),
            "primeira_data": datas[0] if datas else None,
            "ultima_data": datas[-1] if datas else None,
            "exemplos": ri["exemplos"],
        })

    # Cruzamento: mesmo tipo de pedido voltando várias vezes para a mesma rua (>= 2 vezes)
    pedidos_repetidos_out = []
    for (r_key, tslug), lista in rua_tipo_buckets.items():
        if len(lista) < 2:
            continue
        rua_display = pick_best_street_display([x["rua_raw"] for x in lista])
        bairros_cnt = Counter(x["bairro"] for x in lista if x.get("bairro"))
        bairros_list = [b for b, _ in bairros_cnt.most_common()]
        bairro_princ = bairros_list[0] if bairros_list else "Natal"
        # Ordena os pedidos cronologicamente (do mais antigo para o mais recente)
        lista_ord = sorted(lista, key=lambda x: (x.get("data") or "", x["id"]))
        datas_list = [x["data"] for x in lista_ord if x.get("data")]
        autores_dist = {x["autor_id"] for x in lista_ord if x.get("autor_id")}
        pedidos_repetidos_out.append({
            "id": f"{re.sub(r'[^a-z0-9]+', '-', r_key).strip('-')}__{tslug}",
            "rua": rua_display,
            "bairro": bairro_princ,
            "bairros": bairros_list,
            "tipo_slug": tslug,
            "tipo_label": lista_ord[0]["tipo_label"],
            "contagem": len(lista_ord),
            "vereadores_distintos": len(autores_dist),
            "primeira_data": datas_list[0] if datas_list else None,
            "ultima_data": datas_list[-1] if datas_list else None,
            "datas": datas_list,
            "pedidos": [
                {
                    "id": x["id"],
                    "titulo": x["titulo"],
                    "data": x["data"],
                    "autor_id": x["autor_id"],
                    "autor_nome": x["autor_nome"],
                    "autor_partido": x["autor_partido"],
                    "ementa": x["ementa"],
                    "pdf": x["pdf"],
                    "url_sapl": x["url_sapl"],
                }
                for x in lista_ord
            ],
        })
    pedidos_repetidos_out.sort(key=lambda x: (-x["contagem"], -(x["vereadores_distintos"]), x["rua"]))

    vereadores_ativos = [v for v in vereadores_out if v["ativo"]]
    media_presenca = round(
        sum(v["presenca"]["taxa_pct"] for v in vereadores_ativos) / len(vereadores_ativos), 1
    ) if vereadores_ativos else 0

    total_divergentes = sum(1 for v in votacoes_out if v["divergente"])
    divergentes_com_nome = sum(
        1 for v in votacoes_out
        if v["divergente"] and (len(v["votos_contrarios_ids"]) > 0 or len(v["abstencoes_ids"]) > 0)
    )

    grupos_catalogo = [
        {**g, "total": grupos_totais[g["slug"]]}
        for g in GRUPOS_DEFINICAO
    ]

    temas_catalogo = [
        {"slug": slug, "label": label, "total_materias": tema_counts_all[slug], "total_projetos": tema_counts_all[slug]}
        for slug, label, _ in TEMAS_REGRAS
    ] + [{"slug": "outros", "label": "Outros assuntos", "total_materias": tema_counts_all["outros"], "total_projetos": tema_counts_all["outros"]}]

    datas_sess = sorted(s["data_inicio"] for s in sessoes_leg20 if s.get("data_inicio"))
    resumo_out = {
        "gestao": {
            "id": GESTAO_ID,
            "legislatura_numero": 20,
            "titulo": "20ª Legislatura (2025–2028)",
            "periodo_dados": f"{datas_sess[0]} a {datas_sess[-1]}" if datas_sess else "2025–2026",
            "ultima_sessao": datas_sess[-1] if datas_sess else None,
        },
        "kpis": {
            "vereadores_ativos": len(vereadores_ativos),
            "sessoes_total": len(sessoes_leg20),
            "sessoes_ordinarias_com_presenca": total_ord_validas,
            "media_presenca_pct": media_presenca,
            "total_materias": len(todas_mat),
            "total_projetos_lei": grupos_totais["propostas_lei"],
            "total_requerimentos": grupos_totais["melhorias_bairros"],
            "total_homenagens": grupos_totais["homenagens"],
            "total_perguntas_cobrancas": grupos_totais["perguntas_cobrancas"],
            "total_outros": grupos_totais["outros"],
            "total_votacoes": len(votacoes_out),
            "total_votacoes_divergentes": total_divergentes,
            "divergentes_com_vereador_identificado": divergentes_com_nome,
            "total_pares_repetidos": len(pedidos_repetidos_out),
            "total_pares_repetidos_3plus": sum(1 for x in pedidos_repetidos_out if x["contagem"] >= 3),
        },
        "grupos": grupos_catalogo,
        "temas": temas_catalogo,
        "bairros": bairros_resumo,
        "ruas_recorrentes": ruas_recorrentes[:18],
        "pedidos_repetidos_destaque": pedidos_repetidos_out[:12],
        "top_propositores": sorted(
            [
                {
                    "id": v["id"],
                    "nome": v["nome"],
                    "partido": v["partido"],
                    "foto": v["foto"],
                    "total_materias": v["producao"]["total_materias"],
                    "projetos_lei": v["producao"]["grupos"]["propostas_lei"],
                    "requerimentos": v["producao"]["grupos"]["melhorias_bairros"],
                }
                for v in vereadores_ativos
            ],
            key=lambda x: x["total_materias"],
            reverse=True,
        ),
        "votacoes_destaque": [v for v in votacoes_out if v["divergente"]][:12],
        "partidos_ativos": sorted(Counter(v["partido"] for v in vereadores_ativos).items(), key=lambda x: (-x[1], x[0])),
    }

    # Emendas Parlamentares (CGU + Transferegov + SAPL Natal + RN)
    emendas_out, emendas_resumo_home, emendas_mun_by_parl = process_emendas_natal(
        vereadores_out, todas_mat, autores_raw, autor_to_parl, now_iso
    )
    if emendas_resumo_home:
        resumo_out["emendas_resumo"] = emendas_resumo_home
    for v in vereadores_out:
        if v["id"] in emendas_mun_by_parl:
            v["emendas_impositivas_qtd"] = emendas_mun_by_parl[v["id"]]

    # Gastos de Gabinete / Cota Parlamentar CMNat (2025-2026)
    gastos_out, gastos_detalhe_out, gastos_resumo_home, gastos_by_parl = process_gastos_natal(
        vereadores_out, now_iso
    )
    if gastos_resumo_home:
        resumo_out["gastos_resumo"] = gastos_resumo_home
    for v in vereadores_out:
        if v["id"] in gastos_by_parl:
            v["gastos"] = gastos_by_parl[v["id"]]

    meta_path = OUT_DIR / "metadata.json"
    historico = []
    if meta_path.exists():
        try:
            old_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            historico = old_meta.get("historico_sincronizacoes", [])[:19]
        except Exception:
            historico = []

    historico.insert(0, {
        "timestamp": now_iso,
        "sessoes": len(sessoes_leg20),
        "materias": len(todas_mat),
        "votacoes": len(votacoes_out),
        "divergentes_identificadas": f"{divergentes_com_nome}/{total_divergentes}",
    })

    metadata_out = {
        "gestao_id": GESTAO_ID,
        "atualizado_em": now_iso,
        "fonte_oficial": "https://sapl.natal.rn.leg.br/api/",
        "portal_camara": "https://www.cmnat.rn.gov.br/",
        "nota_metodologica": (
            "100% dados oficiais da API REST do SAPL da Câmara Municipal de Natal. "
            "Todas as propostas de 2025 e 2026 são classificadas com a mesma regra determinística em 5 grupos "
            "(Pedidos de melhoria nos bairros, Perguntas e cobranças, Homenagens, Propostas de lei e Outros). "
            "Votações simbólicas exibem placar oficial, observação literal da Câmara e lista de presença na Ordem do Dia."
        ),
        "regras_grupos": grupos_catalogo,
        "contagens": resumo_out["kpis"],
        "historico_sincronizacoes": historico,
    }

    def write_out(path: Path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        kb = path.stat().st_size / 1024
        print(f"[GERADO] {path.relative_to(ROOT)} ({kb:.1f} KB)", flush=True)

    write_out(OUT_DIR / "resumo.json", resumo_out)
    write_out(OUT_DIR / "vereadores.json", vereadores_out)
    write_out(OUT_DIR / "sessoes.json", sessoes_out)
    write_out(OUT_DIR / "votacoes.json", votacoes_out)
    write_out(OUT_DIR / "pedidos_repetidos.json", pedidos_repetidos_out)
    if emendas_out:
        write_out(OUT_DIR / "emendas.json", emendas_out)
    if gastos_out:
        write_out(OUT_DIR / "gastos.json", gastos_out)
    if gastos_detalhe_out:
        write_out(OUT_DIR / "gastos_detalhe.json", gastos_detalhe_out)
    for g in GRUPOS_DEFINICAO:
        slug = g["slug"]
        write_out(GRUPOS_DIR / f"{slug}.json", grupos_items[slug])

    with open(OUT_DIR / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata_out, f, ensure_ascii=False, indent=2)
    print(f"[GERADO] {(OUT_DIR / 'metadata.json').relative_to(ROOT)}", flush=True)

    index_path = PUBLIC_DATA_DIR / "index.json"
    gestoes_existentes = []
    if index_path.exists():
        try:
            old_idx = json.loads(index_path.read_text(encoding="utf-8"))
            gestoes_existentes = [g for g in old_idx.get("gestoes", []) if g.get("id") != GESTAO_ID]
        except Exception:
            pass

    gestao_atual_entry = {
        "id": GESTAO_ID,
        "legislatura": 20,
        "titulo": "20ª Legislatura (2025–2028)",
        "atual": True,
        "periodo_dados": resumo_out["gestao"]["periodo_dados"],
        "atualizado_em": now_iso,
        "kpis": resumo_out["kpis"],
    }
    index_out = {
        "cidade": "Natal-RN",
        "camara": "Câmara Municipal do Natal",
        "gestao_atual": GESTAO_ID,
        "atualizado_em": now_iso,
        "gestoes": [gestao_atual_entry] + gestoes_existentes,
    }
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index_out, f, ensure_ascii=False, indent=2)
    print(f"[GERADO] {index_path.relative_to(ROOT)}", flush=True)

    # Remove arquivos legados projetos.json / requerimentos.json se existirem para não confundir
    for legacy in ("projetos.json", "requerimentos.json"):
        lp = OUT_DIR / legacy
        if lp.exists():
            lp.unlink()

    print("\nResumo dos 5 grupos (soma exata = total de matérias):")
    for g in grupos_catalogo:
        print(f"  {g['titulo']:32s}: {g['total']:5d}")
    print(f"  SOMA = {sum(g['total'] for g in grupos_catalogo)} (total_materias = {len(todas_mat)})")


if __name__ == "__main__":
    main()
