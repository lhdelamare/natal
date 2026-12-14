import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ArrowUpDown,
  BarChart3,
  ExternalLink,
  Info,
  Receipt,
  Search,
  Wallet,
} from 'lucide-react';
import { loadGastos } from '../lib/dataLoader';
import {
  formatCurrency,
  formatCurrencyCompact,
  formatMonth,
  formatNumber,
  normalizeText,
} from '../lib/format';
import type { GastoRankingItem, GastosData } from '../types/dados';
import { Avatar } from '../components/Avatar';
import { Badge } from '../components/Badge';

type PeriodoKey = 'todos' | '2026' | '2025';
type SortKey = 'total_desc' | 'total_asc' | 'media_desc' | 'notas_desc' | 'nome';
type StatusFiltro = 'ativos' | 'inativos' | 'todos';

function getValorPeriodo(item: GastoRankingItem, periodo: PeriodoKey): number {
  if (periodo === '2025') return item.total_2025;
  if (periodo === '2026') return item.total_2026;
  return item.total_geral;
}

export function GastosPage() {
  const [gastos, setGastos] = useState<GastosData | null>(null);
  const [loading, setLoading] = useState(true);

  const [periodo, setPeriodo] = useState<PeriodoKey>('todos');
  const [sortBy, setSortBy] = useState<SortKey>('total_desc');
  const [partido, setPartido] = useState('todos');
  const [statusFiltro, setStatusFiltro] = useState<StatusFiltro>('ativos');
  const [busca, setBusca] = useState('');

  useEffect(() => {
    window.scrollTo(0, 0);
    loadGastos()
      .then(setGastos)
      .catch(() => setGastos(null))
      .finally(() => setLoading(false));
  }, []);

  const totaisPeriodo = useMemo(() => {
    if (!gastos) return null;
    const t = gastos.totais_gerais;
    if (periodo === '2025') {
      return { total: t.total_2025, notas: t.qtd_notas_2025, label: '2025' };
    }
    if (periodo === '2026') {
      return { total: t.total_2026, notas: t.qtd_notas_2026, label: '2026' };
    }
    return { total: t.total_geral, notas: t.qtd_notas, label: '2025–2026' };
  }, [gastos, periodo]);

  const ativosCount = useMemo(() => (gastos?.ranking ?? []).filter((r) => r.ativo).length, [gastos]);
  const inativosCount = useMemo(() => (gastos?.ranking ?? []).filter((r) => !r.ativo).length, [gastos]);

  const partidos = useMemo(() => {
    if (!gastos) return [];
    const map = new Map<string, number>();
    for (const r of gastos.ranking) {
      if (statusFiltro === 'ativos' && !r.ativo) continue;
      if (statusFiltro === 'inativos' && r.ativo) continue;
      map.set(r.partido, (map.get(r.partido) ?? 0) + 1);
    }
    return [...map.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [gastos, statusFiltro]);

  const rankingFiltrado = useMemo(() => {
    if (!gastos) return [];
    const q = normalizeText(busca);
    const base = gastos.ranking.filter((r) => {
      if (statusFiltro === 'ativos' && !r.ativo) return false;
      if (statusFiltro === 'inativos' && r.ativo) return false;
      if (partido !== 'todos' && r.partido !== partido) return false;
      if (q && !normalizeText(r.nome).includes(q) && !normalizeText(r.partido).includes(q)) return false;
      return true;
    });

    return [...base].sort((a, b) => {
      const va = getValorPeriodo(a, periodo);
      const vb = getValorPeriodo(b, periodo);
      switch (sortBy) {
        case 'total_asc':
          return va - vb || a.nome.localeCompare(b.nome);
        case 'media_desc':
          return b.media_mensal - a.media_mensal || a.nome.localeCompare(b.nome);
        case 'notas_desc':
          return b.qtd_notas - a.qtd_notas || a.nome.localeCompare(b.nome);
        case 'nome':
          return a.nome.localeCompare(b.nome);
        default:
          return vb - va || a.nome.localeCompare(b.nome);
      }
    });
  }, [gastos, periodo, sortBy, partido, statusFiltro, busca]);

  const maxValorBarra = useMemo(() => {
    let m = 1;
    for (const r of rankingFiltrado) {
      const v = getValorPeriodo(r, periodo);
      if (v > m) m = v;
    }
    return m;
  }, [rankingFiltrado, periodo]);

  const mensalFiltrado = useMemo(() => {
    if (!gastos) return [];
    return gastos.mensal.filter((m) => {
      if (periodo === '2025') return m.ano === 2025;
      if (periodo === '2026') return m.ano === 2026;
      return true;
    });
  }, [gastos, periodo]);

  const maxMes = useMemo(() => Math.max(...mensalFiltrado.map((m) => m.total), 1), [mensalFiltrado]);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 lg:px-6 py-12">
        <div className="animate-pulse flex flex-col gap-4">
          <div className="h-10 w-72 bg-slate-100 rounded-2xl" />
          <div className="h-28 w-full bg-slate-100 rounded-3xl" />
          <div className="h-72 w-full bg-slate-100 rounded-3xl" />
        </div>
      </div>
    );
  }

  if (!gastos || !totaisPeriodo) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center flex flex-col items-center gap-3">
        <h1 className="font-headline text-headline-md font-bold text-slate-900">Dados de gastos indisponíveis</h1>
        <p className="font-body text-body-md text-slate-600">
          Execute a coleta da Transparência CMNat para gerar os dados de Cota Parlamentar.
        </p>
      </div>
    );
  }

  const topCat = gastos.por_categoria[0];

  return (
    <div className="max-w-7xl mx-auto px-4 lg:px-6 py-8 lg:py-12 flex flex-col gap-8">
      {/* Cabeçalho */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-5 border-b border-slate-200/80">
        <div className="flex flex-col gap-1.5">
          <span className="font-label text-[11px] uppercase tracking-[0.12em] font-semibold text-slate-500">
            Portal da Transparência · Câmara Municipal do Natal
          </span>
          <h1 className="font-headline text-headline-lg-mobile lg:text-headline-lg font-bold tracking-tight text-slate-950">
            Gastos de Gabinete (Cota Parlamentar)
          </h1>
          <p className="font-body text-body-lg text-slate-600 max-w-2xl">
            Ranking oficial da Verba Indenizatória / Cota Parlamentar prestada pelos vereadores de Natal em 2025 e 2026:
            combustível, locação de veículos, consultorias, divulgação, material de gabinete e serviços. Toque em
            qualquer vereador para abrir todas as notas fiscais mês a mês.
          </p>
        </div>

        <a
          href={gastos.fonte_oficial}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-slate-200 bg-white hover:border-slate-400 font-label text-label-sm text-slate-700 shrink-0 w-fit transition-colors"
        >
          <ExternalLink className="w-3.5 h-3.5" />
          <span>Fonte oficial (CMNat)</span>
        </a>
      </div>

      {/* Seletor de período + KPIs */}
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex items-center gap-1 bg-slate-100 p-1 rounded-full">
            {(
              [
                ['todos', '2025 + 2026'],
                ['2026', 'Apenas 2026'],
                ['2025', 'Apenas 2025'],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setPeriodo(k)}
                className={`px-4 py-1.5 rounded-full font-label text-label-sm transition-colors ${
                  periodo === k ? 'bg-slate-900 text-white font-semibold shadow-xs' : 'text-slate-600 hover:text-slate-950'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {/* 4 KPI cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <div className="bg-slate-950 text-white rounded-3xl p-5 flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase tracking-wider text-emerald-300">
              Total Cota Parlamentar ({totaisPeriodo.label})
            </span>
            <span className="font-headline text-[26px] font-bold tabular-nums">
              {formatCurrency(totaisPeriodo.total)}
            </span>
            <span className="font-body text-[12px] text-slate-300">
              Ressarcimentos oficiais publicados pela CMNat
            </span>
          </div>

          <div className="bg-blue-50/70 border border-blue-200/80 rounded-3xl p-5 flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase tracking-wider text-blue-800">
              Notas fiscais registradas
            </span>
            <span className="font-headline text-[26px] font-bold text-blue-950 tabular-nums">
              {formatNumber(totaisPeriodo.notas)}
            </span>
            <span className="font-body text-[12px] text-blue-900/75">
              Com fornecedor, CNPJ/CPF e valor ressarcido
            </span>
          </div>

          <div className="bg-emerald-50/70 border border-emerald-200/80 rounded-3xl p-5 flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase tracking-wider text-emerald-800">
              Maior tipo de despesa (geral)
            </span>
            <span className="font-headline text-[22px] font-bold text-emerald-950 tabular-nums">
              {topCat ? formatCurrencyCompact(topCat.total) : '—'}
            </span>
            <span className="font-body text-[12px] text-emerald-900/80 line-clamp-1">
              {topCat
                ? `${topCat.categoria} (${((topCat.total / Math.max(gastos.totais_gerais.total_geral, 1)) * 100).toFixed(1)}%)`
                : 'Sem dados'}
            </span>
          </div>

          <div className="bg-amber-50/70 border border-amber-200/80 rounded-3xl p-5 flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase tracking-wider text-amber-900">
              Vereadores com prestação
            </span>
            <span className="font-headline text-[26px] font-bold text-amber-950 tabular-nums">
              {gastos.totais_gerais.qtd_vereadores}
            </span>
            <span className="font-body text-[12px] text-amber-900/80">
              2025: {formatCurrencyCompact(gastos.totais_gerais.total_2025)} · 2026:{' '}
              {formatCurrencyCompact(gastos.totais_gerais.total_2026)}
            </span>
          </div>
        </div>
      </div>

      {/* Nota de transparência sobre escopo (Cota Parlamentar vs Folha de Assessores) */}
      <div className="bg-slate-50/90 border border-slate-200/80 rounded-2xl p-4 flex items-start gap-3">
        <Info className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <p className="font-body text-body-sm text-slate-600 leading-relaxed">
          <strong className="text-slate-900">O que entra nesta conta:</strong> {gastos.nota_escopo} Vereadores que
          assumiram no meio do mandato ou ficaram licenciados têm menos meses computados — o número de meses aparece em
          cada linha.
        </p>
      </div>

      {/* Gráfico mensal + Categorias de despesa */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        {mensalFiltrado.length > 0 && (
          <div className="lg:col-span-7 bg-white border border-slate-200/90 rounded-3xl p-5 flex flex-col gap-4 shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="font-headline text-title-lg font-bold text-slate-950 flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-blue-600" />
                  <span>Gastos mês a mês ({totaisPeriodo.label})</span>
                </h2>
                <p className="font-body text-[12.5px] text-slate-500">
                  Soma mensal de notas ressarcidas da Cota Parlamentar
                </p>
              </div>
              <span className="font-mono text-[11px] text-slate-400">{mensalFiltrado.length} meses</span>
            </div>

            <div className="overflow-x-auto pb-1">
              <div className="min-w-[460px] flex items-end gap-1.5 h-40 pt-4">
                {mensalFiltrado.map((m) => {
                  const pct = (m.total / maxMes) * 100;
                  return (
                    <div
                      key={m.ym}
                      className="flex-1 flex flex-col items-center gap-1"
                      title={`${formatMonth(m.ym)}: ${formatCurrency(m.total)} (${m.qtd_notas} notas)`}
                    >
                      <span className="font-mono text-[9.5px] text-slate-500 tabular-nums">
                        {(m.total / 1000).toFixed(0)}k
                      </span>
                      <div className="w-full h-24 bg-slate-100 rounded-lg flex items-end overflow-hidden p-0.5">
                        <div
                          className="w-full bg-[#1D63DC] rounded-md"
                          style={{ height: `${Math.max(pct, 6)}%` }}
                        />
                      </div>
                      <span className="font-mono text-[10px] text-slate-500 whitespace-nowrap">
                        {formatMonth(m.ym)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        <div className="lg:col-span-5 bg-white border border-slate-200/90 rounded-3xl p-5 flex flex-col gap-3.5 shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
          <div>
            <h2 className="font-headline text-title-lg font-bold text-slate-950 flex items-center gap-2">
              <Receipt className="w-4 h-4 text-emerald-600" />
              <span>Onde o dinheiro foi gasto</span>
            </h2>
            <p className="font-body text-[12.5px] text-slate-500">
              Principais categorias da Cota Parlamentar (2025–2026)
            </p>
          </div>

          <div className="flex flex-col gap-2.5">
            {gastos.por_categoria.slice(0, 6).map((cat) => {
              const catPct = (cat.total / Math.max(gastos.totais_gerais.total_geral, 1)) * 100;
              return (
                <div key={cat.categoria} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between gap-2 text-[12.5px]">
                    <span className="font-medium text-slate-800 truncate">{cat.categoria}</span>
                    <span className="font-mono font-bold text-slate-950 whitespace-nowrap tabular-nums">
                      {formatCurrencyCompact(cat.total)}{' '}
                      <span className="font-normal text-[11px] text-slate-400">({catPct.toFixed(0)}%)</span>
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-emerald-600"
                      style={{ width: `${Math.max(catPct, 2)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Ranking de vereadores */}
      <section className="flex flex-col gap-5">
        <div className="flex flex-col gap-3">
          <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
            <div className="flex items-center bg-slate-100/90 border border-transparent rounded-full px-4 py-2 focus-within:bg-white focus-within:border-slate-300 flex-1 max-w-md transition-all">
              <Search className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                type="search"
                value={busca}
                onChange={(e) => setBusca(e.target.value)}
                placeholder="Encontrar vereador ou partido..."
                className="w-full bg-transparent border-0 pl-2.5 font-body text-body-sm text-slate-900 placeholder:text-slate-500 focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {/* Seletor de 3 opções */}
              <div className="inline-flex flex-wrap items-center gap-1 bg-slate-100 p-1 rounded-full">
                {(
                  [
                    ['ativos', `Em exercício (${ativosCount})`],
                    ['inativos', `Afastados / licenciados (${inativosCount})`],
                    ['todos', `Todos (${gastos.ranking.length})`],
                  ] as const
                ).map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => {
                      setStatusFiltro(k);
                      setPartido('todos');
                    }}
                    className={`px-3 py-1.5 rounded-full font-label text-[12px] transition-colors ${
                      statusFiltro === k
                        ? 'bg-slate-900 text-white font-semibold shadow-xs'
                        : 'text-slate-600 hover:text-slate-950'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="inline-flex items-center gap-2 bg-white border border-slate-200 rounded-full px-4 py-2 shadow-xs">
                <ArrowUpDown className="w-3.5 h-3.5 text-slate-400" />
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as SortKey)}
                  aria-label="Ordenar ranking de gastos"
                  className="bg-transparent border-0 font-label text-label-sm text-slate-800 focus:outline-none cursor-pointer"
                >
                  <option value="total_desc">Maior gasto no período</option>
                  <option value="total_asc">Menor gasto no período</option>
                  <option value="media_desc">Maior média mensal</option>
                  <option value="notas_desc">Mais notas fiscais</option>
                  <option value="nome">Ordem alfabética (A–Z)</option>
                </select>
              </div>
            </div>
          </div>

          {/* Filtro por partido */}
          {partidos.length > 1 && (
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setPartido('todos')}
                className={`px-3 py-1 rounded-full border font-label text-[12px] transition-colors ${
                  partido === 'todos'
                    ? 'bg-slate-900 text-white border-slate-900 font-semibold'
                    : 'bg-white text-slate-600 border-slate-200 hover:border-slate-400'
                }`}
              >
                Todos os partidos
              </button>
              {partidos.map(([sigla, cnt]) => (
                <button
                  key={sigla}
                  type="button"
                  onClick={() => setPartido(partido === sigla ? 'todos' : sigla)}
                  className={`px-3 py-1 rounded-full border font-label text-[12px] transition-colors ${
                    partido === sigla
                      ? 'bg-slate-900 text-white border-slate-900 font-semibold'
                      : 'bg-white text-slate-600 border-slate-200 hover:border-slate-400'
                  }`}
                >
                  {sigla} ({cnt})
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Lista de vereadores */}
        <div className="bg-white border border-slate-200/90 rounded-3xl divide-y divide-slate-100 overflow-hidden shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
          {rankingFiltrado.length === 0 ? (
            <div className="p-10 text-center font-body text-slate-500">
              Nenhum vereador encontrado para esses filtros.
            </div>
          ) : (
            rankingFiltrado.map((r, idx) => {
              const valor = getValorPeriodo(r, periodo);
              const pct = Math.min(100, Math.max(2, (valor / maxValorBarra) * 100));
              return (
                <Link
                  key={r.id}
                  to={`/vereadores/${r.id}#gastos`}
                  className="p-4 sm:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-slate-50/80 transition-colors"
                >
                  <div className="flex items-center gap-3.5 min-w-0">
                    <span className="font-mono text-[12px] font-bold text-slate-400 w-7 shrink-0">
                      #{idx + 1}
                    </span>
                    <Avatar src={r.foto} name={r.nome} size="md" />
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-headline text-title-md font-bold text-slate-950 truncate">
                          {r.nome}
                        </span>
                        <span className="px-2 py-0.5 rounded-md bg-slate-900 text-white font-label text-[10px] font-bold uppercase">
                          {r.partido}
                        </span>
                        {!r.ativo && <Badge variant="neutral">Afastado</Badge>}
                      </div>
                      <p className="font-body text-[12.5px] text-slate-500 mt-0.5 truncate">
                        {formatNumber(r.qtd_notas)} notas (2025–2026) · {r.meses_com_dados} meses · média{' '}
                        <span className="font-mono text-slate-700">{formatCurrency(r.media_mensal)}/mês</span>
                        {r.top_categoria ? ` · Principal: ${r.top_categoria}` : ''}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-4 md:w-80 shrink-0">
                    <div className="flex-1 flex flex-col gap-1">
                      <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                        <div className="h-full bg-slate-900 rounded-full" style={{ width: `${pct}%` }} />
                      </div>
                      <div className="flex items-center justify-between font-mono text-[10.5px] text-slate-500">
                        <span>2025: {formatCurrencyCompact(r.total_2025)}</span>
                        <span>2026: {formatCurrencyCompact(r.total_2026)}</span>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      <span className="font-headline text-[19px] font-bold text-slate-950 tabular-nums block">
                        {formatCurrency(valor)}
                      </span>
                      <span className="inline-flex items-center gap-1 font-label text-[11.5px] font-semibold text-blue-700">
                        <Wallet className="w-3 h-3" />
                        Ver notas
                        <ArrowRight className="w-3 h-3" />
                      </span>
                    </div>
                  </div>
                </Link>
              );
            })
          )}
        </div>
      </section>
    </div>
  );
}
