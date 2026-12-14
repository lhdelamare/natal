import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  Calendar,
  ExternalLink,
  Info,
  Receipt,
  Search,
  Wallet,
} from 'lucide-react';
import type { Vereador, VereadorGastoDetalhe } from '../types/dados';
import { formatCurrency, formatDate, formatMonth, formatNumber, normalizeText } from '../lib/format';

interface VereadorGastosSectionProps {
  vereador: Vereador;
  detalhe: VereadorGastoDetalhe | null;
  loading?: boolean;
}

export function VereadorGastosSection({ vereador, detalhe, loading }: VereadorGastosSectionProps) {
  const [anoFiltro, setAnoFiltro] = useState<'todos' | '2026' | '2025'>('todos');
  const [mesSelecionado, setMesSelecionado] = useState<string>('todos');
  const [catFiltro, setCatFiltro] = useState<string>('todos');
  const [buscaNota, setBuscaNota] = useState('');
  const [notasLimit, setNotasLimit] = useState(25);

  const mesesDisponiveis = useMemo(() => {
    if (!detalhe) return [];
    return detalhe.mensal.filter((m) => anoFiltro === 'todos' || String(m.ano) === anoFiltro);
  }, [detalhe, anoFiltro]);

  const notasFiltradas = useMemo(() => {
    if (!detalhe) return [];
    const q = normalizeText(buscaNota);
    return detalhe.notas.filter((n) => {
      if (anoFiltro !== 'todos' && String(n.ano) !== anoFiltro) return false;
      if (mesSelecionado !== 'todos' && n.ym !== mesSelecionado) return false;
      if (catFiltro !== 'todos' && n.tipo_despesa !== catFiltro) return false;
      if (q) {
        const hay = normalizeText(`${n.tipo_despesa} ${n.fornecedor} ${n.cnpj_cpf} ${n.numero_nota} ${n.fundamento_legal}`);
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [detalhe, anoFiltro, mesSelecionado, catFiltro, buscaNota]);

  const totalFiltrado = useMemo(
    () => notasFiltradas.reduce((acc, n) => acc + n.valor_ressarcido, 0),
    [notasFiltradas],
  );

  const categoriasFiltradas = useMemo(() => {
    const map = new Map<string, { total: number; qtd: number }>();
    for (const n of notasFiltradas) {
      const cur = map.get(n.tipo_despesa) ?? { total: 0, qtd: 0 };
      cur.total += n.valor_ressarcido;
      cur.qtd += 1;
      map.set(n.tipo_despesa, cur);
    }
    return [...map.entries()]
      .map(([categoria, v]) => ({ categoria, total: v.total, qtd: v.qtd }))
      .sort((a, b) => b.total - a.total);
  }, [notasFiltradas]);

  if (loading) {
    return (
      <section id="gastos" className="bg-white border border-slate-200/90 rounded-3xl p-6 animate-pulse">
        <div className="h-7 w-64 bg-slate-100 rounded-xl mb-4" />
        <div className="h-40 w-full bg-slate-100 rounded-2xl" />
      </section>
    );
  }

  if (!detalhe) {
    return (
      <section
        id="gastos"
        className="bg-white border border-slate-200/90 rounded-3xl p-6 flex flex-col gap-3 shadow-[0_2px_12px_rgba(15,23,42,0.03)]"
      >
        <h2 className="font-headline text-headline-md font-bold text-slate-950 flex items-center gap-2">
          <Wallet className="w-5 h-5 text-emerald-700" />
          <span>Gastos de gabinete (Cota Parlamentar)</span>
        </h2>
        <p className="font-body text-body-sm text-slate-600">
          Não há registros de Cota Parlamentar (Verba Indenizatória) encontrados para {vereador.nome} em 2025–2026 no
          portal oficial da Câmara Municipal de Natal.
        </p>
      </section>
    );
  }

  const maxCat = Math.max(...categoriasFiltradas.map((c) => c.total), 1);

  return (
    <section
      id="gastos"
      className="bg-white border border-slate-200/90 rounded-3xl p-5 sm:p-6 flex flex-col gap-6 shadow-[0_2px_12px_rgba(15,23,42,0.03)]"
    >
      {/* Cabeçalho */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div>
          <h2 className="font-headline text-headline-md font-bold text-slate-950 flex items-center gap-2">
            <Wallet className="w-5 h-5 text-emerald-700" />
            <span>Cota Parlamentar de {vereador.nome}</span>
          </h2>
          <p className="font-body text-body-sm text-slate-600 mt-1">
            Verba indenizatória ressarcida nota fiscal por nota fiscal em 2025–2026, direto do portal oficial da Câmara
            Municipal do Natal.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Link
            to="/gastos"
            className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-label text-label-sm font-semibold transition-colors"
          >
            <span>Comparar todos</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
          <a
            href={detalhe.url_transparencia}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full border border-slate-200 bg-white hover:border-slate-400 font-label text-label-sm text-slate-600 transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Fonte oficial (CMNat)</span>
          </a>
        </div>
      </div>

      {/* Nota transparente de escopo (folha/assessores) */}
      <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-3.5 flex items-start gap-2.5">
        <Info className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
        <p className="font-body text-[12.5px] text-slate-600 leading-relaxed">
          <strong className="text-slate-900">Escopo oficial:</strong> os valores abaixo referem-se exclusivamente à{' '}
          <strong className="text-slate-900">Cota Parlamentar (Verba Indenizatória)</strong> publicada nota a nota pela
          CMNat. A folha nominal de salários e a lista nominal de assessores por gabinete não são disponibilizadas via
          API aberta pela Câmara de Natal.
        </p>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-emerald-50/75 border border-emerald-200/80 rounded-2xl p-4">
          <span className="font-label text-[10.5px] uppercase tracking-wider text-emerald-800 block">
            Total ressarcido (2025–2026)
          </span>
          <span className="font-headline text-[22px] font-bold text-emerald-950 tabular-nums">
            {formatCurrency(detalhe.total_geral)}
          </span>
          <span className="font-mono text-[11px] text-emerald-800/80 block mt-0.5">
            {detalhe.posicao_ativos ? `#${detalhe.posicao_ativos}º entre ativos` : `#${detalhe.posicao_geral}º geral`}
          </span>
        </div>

        <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4">
          <span className="font-label text-[10.5px] uppercase tracking-wider text-slate-500 block">Em 2025</span>
          <span className="font-headline text-[20px] font-bold text-slate-900 tabular-nums">
            {formatCurrency(detalhe.total_2025)}
          </span>
        </div>

        <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4">
          <span className="font-label text-[10.5px] uppercase tracking-wider text-slate-500 block">Em 2026</span>
          <span className="font-headline text-[20px] font-bold text-slate-900 tabular-nums">
            {formatCurrency(detalhe.total_2026)}
          </span>
        </div>

        <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4">
          <span className="font-label text-[10.5px] uppercase tracking-wider text-slate-500 block">
            Média mensal ({detalhe.meses_com_dados} meses)
          </span>
          <span className="font-headline text-[20px] font-bold text-slate-900 tabular-nums">
            {formatCurrency(detalhe.media_mensal)}
          </span>
          <span className="font-mono text-[11px] text-slate-500 block mt-0.5">
            {formatNumber(detalhe.qtd_notas)} notas fiscais
          </span>
        </div>
      </div>

      {/* Filtro por ano e mês */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="inline-flex items-center gap-1 bg-slate-100 rounded-full p-1">
          {(['todos', '2026', '2025'] as const).map((y) => (
            <button
              key={y}
              type="button"
              onClick={() => {
                setAnoFiltro(y);
                setMesSelecionado('todos');
                setNotasLimit(25);
              }}
              className={`px-3.5 py-1.5 rounded-full font-mono text-[12px] transition-colors ${
                anoFiltro === y ? 'bg-slate-900 text-white font-bold shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {y === 'todos' ? '2025 e 2026' : y}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={mesSelecionado}
            onChange={(e) => {
              setMesSelecionado(e.target.value);
              setNotasLimit(25);
            }}
            aria-label="Filtrar gastos por mês"
            className="rounded-full border border-slate-200 bg-white px-4 py-2 font-mono text-[12px] text-slate-800"
          >
            <option value="todos">Todos os meses ({mesesDisponiveis.length})</option>
            {mesesDisponiveis.map((m) => (
              <option key={m.ym} value={m.ym}>
                {formatMonth(m.ym)} · {formatCurrency(m.total)}
              </option>
            ))}
          </select>

          <select
            value={catFiltro}
            onChange={(e) => {
              setCatFiltro(e.target.value);
              setNotasLimit(25);
            }}
            aria-label="Filtrar por tipo de despesa"
            className="rounded-full border border-slate-200 bg-white px-4 py-2 font-body text-body-sm text-slate-800 max-w-[240px]"
          >
            <option value="todos">Todos os tipos de despesa</option>
            {detalhe.por_categoria.map((c) => (
              <option key={c.categoria} value={c.categoria}>
                {c.categoria}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Resumo mensal com botão único "Ver detalhes" */}
      <div className="flex flex-col gap-2.5">
        <span className="font-label text-[11px] uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5" />
          Resumo mensal ({mesesDisponiveis.length} meses com prestação de contas)
        </span>
        <div className="border border-slate-200/80 rounded-2xl divide-y divide-slate-100 max-h-80 overflow-y-auto">
          {mesesDisponiveis.map((m) => {
            const ativoMes = mesSelecionado === m.ym;
            return (
              <div
                key={m.ym}
                className={`px-4 py-3 flex flex-wrap items-center justify-between gap-2 transition-colors ${
                  ativoMes ? 'bg-emerald-50/70' : 'hover:bg-slate-50/70'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="font-mono text-[13px] font-bold text-slate-900 w-16 shrink-0">
                    {formatMonth(m.ym)}
                  </span>
                  <span className="font-body text-body-sm text-slate-500">
                    {m.qtd_notas} {m.qtd_notas === 1 ? 'nota fiscal' : 'notas fiscais'}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-[14px] font-bold text-emerald-900 tabular-nums">
                    {formatCurrency(m.total)}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setMesSelecionado(ativoMes ? 'todos' : m.ym);
                      setNotasLimit(50);
                      if (!ativoMes) {
                        document.getElementById('notas-fiscais-gabinete')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                      }
                    }}
                    className={`px-3 py-1 rounded-full font-label text-[12px] font-semibold transition-colors ${
                      ativoMes
                        ? 'bg-slate-900 text-white'
                        : 'bg-blue-50 text-blue-700 hover:bg-blue-100'
                    }`}
                  >
                    {ativoMes ? 'Mês selecionado' : 'Ver detalhes'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Distribuição por tipo de despesa (no filtro atual) */}
      {categoriasFiltradas.length > 0 && (
        <div className="flex flex-col gap-2.5">
          <span className="font-label text-[11px] uppercase tracking-wider text-slate-500">
            Onde o recurso foi gasto {mesSelecionado !== 'todos' ? `em ${formatMonth(mesSelecionado)}` : ''}
          </span>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {categoriasFiltradas.slice(0, 8).map((c) => {
              const pct = (c.total / maxCat) * 100;
              const selected = catFiltro === c.categoria;
              return (
                <button
                  key={c.categoria}
                  type="button"
                  onClick={() => setCatFiltro(selected ? 'todos' : c.categoria)}
                  className={`text-left p-3 rounded-2xl border transition-colors ${
                    selected
                      ? 'border-emerald-500 bg-emerald-50/70'
                      : 'border-slate-200/80 bg-slate-50/50 hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-body-sm">
                    <span className="font-medium text-slate-800 truncate">{c.categoria}</span>
                    <span className="font-mono font-bold text-slate-900 shrink-0 tabular-nums">
                      {formatCurrency(c.total)}
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-slate-200/80 mt-2 overflow-hidden">
                    <div className="h-full bg-emerald-600 rounded-full" style={{ width: `${Math.max(pct, 3)}%` }} />
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Principais fornecedores */}
      {detalhe.top_fornecedores.length > 0 && mesSelecionado === 'todos' && catFiltro === 'todos' && !buscaNota && (
        <div className="flex flex-col gap-2.5">
          <span className="font-label text-[11px] uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
            <Building2 className="w-3.5 h-3.5" />
            Principais fornecedores pagos pelo gabinete (2025–2026)
          </span>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {detalhe.top_fornecedores.slice(0, 6).map((f) => (
              <div
                key={`${f.fornecedor}-${f.cnpj_cpf}`}
                className="px-3.5 py-2.5 rounded-2xl border border-slate-200/70 bg-white flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <span className="font-body text-[13px] font-semibold text-slate-900 block truncate">
                    {f.fornecedor}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {f.cnpj_cpf || 'CPF/CNPJ não informado'} · {f.qtd} {f.qtd === 1 ? 'nota' : 'notas'}
                  </span>
                </div>
                <span className="font-mono text-[13px] font-bold text-emerald-900 shrink-0 tabular-nums">
                  {formatCurrency(f.total)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Lista detalhada nota fiscal por nota fiscal */}
      <div id="notas-fiscais-gabinete" className="flex flex-col gap-3 pt-2 border-t border-slate-100">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="font-headline text-title-md font-bold text-slate-950 flex items-center gap-2">
              <Receipt className="w-4 h-4 text-emerald-700" />
              <span>
                Notas fiscais ({formatNumber(notasFiltradas.length)}) · {formatCurrency(totalFiltrado)}
              </span>
            </h3>
            {mesSelecionado !== 'todos' && (
              <button
                type="button"
                onClick={() => setMesSelecionado('todos')}
                className="font-label text-[12px] text-blue-700 hover:underline mt-0.5"
              >
                Mostrando apenas {formatMonth(mesSelecionado)} · ver todos os meses
              </button>
            )}
          </div>

          <div className="flex items-center bg-slate-100/90 rounded-full px-3.5 py-2 w-full sm:w-64">
            <Search className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="search"
              value={buscaNota}
              onChange={(e) => {
                setBuscaNota(e.target.value);
                setNotasLimit(25);
              }}
              placeholder="Buscar fornecedor, CNPJ ou nota..."
              className="w-full bg-transparent border-0 pl-2 font-body text-body-sm text-slate-900 placeholder:text-slate-500 focus:outline-none"
            />
          </div>
        </div>

        {notasFiltradas.length === 0 ? (
          <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-6 text-center font-body text-body-sm text-slate-500">
            Nenhuma nota fiscal encontrada para essa combinação de filtros.
          </div>
        ) : (
          <div className="border border-slate-200/90 rounded-2xl divide-y divide-slate-100 overflow-hidden">
            {notasFiltradas.slice(0, notasLimit).map((n, idx) => (
              <div
                key={`${n.ym}-${n.numero_nota}-${n.cnpj_cpf}-${idx}`}
                className="p-3.5 sm:p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-slate-50/70 transition-colors"
              >
                <div className="flex flex-col gap-0.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-[11.5px] text-slate-500">
                    <span>{formatDate(n.data)}</span>
                    <span className="text-slate-300">·</span>
                    <span className="font-label font-semibold text-emerald-800">{n.tipo_despesa}</span>
                    {n.numero_nota && (
                      <>
                        <span className="text-slate-300">·</span>
                        <span>Nota {n.numero_nota}</span>
                      </>
                    )}
                  </div>
                  <span className="font-body text-[14px] font-semibold text-slate-900">{n.fornecedor}</span>
                  <span className="font-mono text-[11.5px] text-slate-500">
                    {n.cnpj_cpf || 'Sem CNPJ/CPF'}
                    {n.fundamento_legal ? ` · ${n.fundamento_legal}` : ''}
                  </span>
                </div>

                <div className="flex sm:flex-col items-baseline sm:items-end gap-2 sm:gap-0.5 shrink-0">
                  <span className="font-mono text-[15px] font-bold text-emerald-900 tabular-nums">
                    {formatCurrency(n.valor_ressarcido)}
                  </span>
                  {Math.abs(n.valor_nota - n.valor_ressarcido) > 0.01 && (
                    <span className="font-mono text-[11px] text-slate-400">
                      Nota: {formatCurrency(n.valor_nota)}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {notasFiltradas.length > notasLimit && (
          <button
            type="button"
            onClick={() => setNotasLimit((l) => l + 40)}
            className="self-center px-5 py-2 rounded-full border border-slate-200 bg-white hover:border-slate-400 font-label text-label-sm text-slate-800 transition-colors"
          >
            Carregar mais notas ({notasFiltradas.length - notasLimit} restantes)
          </button>
        )}
      </div>
    </section>
  );
}
