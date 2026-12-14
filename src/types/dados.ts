export type GrupoSlug =
  | 'melhorias_bairros'
  | 'perguntas_cobrancas'
  | 'homenagens'
  | 'propostas_lei'
  | 'outros';

export interface GrupoCatalogo {
  slug: GrupoSlug;
  titulo: string;
  resumo: string;
  regra: string;
  url_sapl: string;
  total: number;
}

export type GruposContagem = Record<GrupoSlug, number>;

export interface GestaoResumoIndex {
  id: string;
  legislatura: number;
  titulo: string;
  atual: boolean;
  periodo_dados: string;
  atualizado_em: string;
  kpis: KpisGerais;
}

export interface IndexData {
  cidade: string;
  camara: string;
  gestao_atual: string;
  atualizado_em: string;
  gestoes: GestaoResumoIndex[];
}

export interface KpisGerais {
  vereadores_ativos: number;
  sessoes_total: number;
  sessoes_ordinarias_com_presenca: number;
  media_presenca_pct: number;
  total_materias: number;
  total_projetos_lei: number;
  total_requerimentos: number;
  total_homenagens: number;
  total_perguntas_cobrancas?: number;
  total_outros?: number;
  total_votacoes: number;
  total_votacoes_divergentes: number;
  divergentes_com_vereador_identificado: number;
  total_pares_repetidos?: number;
  total_pares_repetidos_3plus?: number;
}

export interface TemaCatalogo {
  slug: string;
  label: string;
  total_materias: number;
  total_projetos: number;
}

export interface BairroResumo {
  bairro: string;
  total_pedidos: number;
  top_vereadores: {
    id: number;
    nome: string;
    partido: string;
    count: number;
  }[];
  top_temas: {
    slug: string;
    count: number;
  }[];
}

export interface RuaRecorrente {
  rua: string;
  bairro: string;
  vezes: number;
  tema: string;
  vereadores_distintos: number;
  primeira_data: string | null;
  ultima_data: string | null;
  exemplos: {
    id: number;
    titulo: string;
    data: string | null;
    ementa: string;
    autor: string;
  }[];
}

export interface TopPropositor {
  id: number;
  nome: string;
  partido: string;
  foto: string | null;
  total_materias: number;
  projetos_lei: number;
  requerimentos: number;
}

export interface PedidoRepetidoOcorrencia {
  id: number;
  titulo: string;
  data: string | null;
  autor_id: number | null;
  autor_nome: string;
  autor_partido: string;
  ementa: string;
  pdf: string | null;
  url_sapl: string;
}

export interface PedidoRepetidoGrupo {
  id: string;
  rua: string;
  bairro: string;
  bairros: string[];
  tipo_slug: string;
  tipo_label: string;
  contagem: number;
  vereadores_distintos: number;
  primeira_data: string | null;
  ultima_data: string | null;
  datas: string[];
  pedidos: PedidoRepetidoOcorrencia[];
}

/* ==================== GASTOS (COTA PARLAMENTAR CMNAT) ==================== */

export interface GastoCategoriaItem {
  categoria: string;
  total: number;
  qtd?: number;
}

export interface GastoRankingItem {
  id: number;
  nome: string;
  partido: string;
  foto: string | null;
  ativo: boolean;
  total_geral: number;
  total_2025: number;
  total_2026: number;
  qtd_notas: number;
  meses_com_dados: number;
  media_mensal: number;
  posicao_geral: number;
  posicao_ativos: number | null;
  top_categoria: string;
  por_categoria: GastoCategoriaItem[];
}

export interface GastoNotaFiscal {
  ano: number;
  mes: number;
  ym: string;
  data: string;
  fundamento_legal: string;
  tipo_despesa: string;
  fornecedor: string;
  cnpj_cpf: string;
  numero_nota: string;
  valor_nota: number;
  valor_ressarcido: number;
}

export interface GastoMensalResumo {
  ym: string;
  ano: number;
  mes: number;
  total: number;
  qtd_notas: number;
  por_categoria?: { categoria: string; total: number }[];
}

export interface GastosData {
  periodo: string;
  atualizado_em: string;
  fonte_oficial: string;
  fonte_2025: string;
  folha_disponivel: boolean;
  nota_escopo: string;
  totais_gerais: {
    total_geral: number;
    total_2025: number;
    total_2026: number;
    qtd_notas: number;
    qtd_notas_2025: number;
    qtd_notas_2026: number;
    qtd_vereadores: number;
  };
  por_categoria: GastoCategoriaItem[];
  mensal: GastoMensalResumo[];
  ranking: GastoRankingItem[];
}

export interface VereadorGastoDetalhe {
  id: number;
  nome: string;
  url_transparencia: string;
  total_geral: number;
  total_2025: number;
  total_2026: number;
  qtd_notas: number;
  meses_com_dados: number;
  media_mensal: number;
  posicao_geral: number;
  posicao_ativos: number | null;
  por_categoria: GastoCategoriaItem[];
  mensal: GastoMensalResumo[];
  top_fornecedores: {
    fornecedor: string;
    cnpj_cpf: string;
    total: number;
    qtd: number;
  }[];
  notas: GastoNotaFiscal[];
}

export interface GastosResumoHome {
  fonte_oficial: string;
  total_geral: number;
  total_2025: number;
  total_2026: number;
  qtd_notas: number;
  top_categorias: GastoCategoriaItem[];
  top_gastadores: {
    id: number;
    nome: string;
    partido: string;
    foto: string | null;
    total_geral: number;
    qtd_notas: number;
    media_mensal: number;
  }[];
  menor_gasto_ativo: {
    id: number;
    nome: string;
    partido: string;
    total_geral: number;
  } | null;
}

/* ==================== EMENDAS PARLAMENTARES ==================== */

export interface EmendaRepasseFederal {
  codigo_emenda: string;
  ano_emenda: number;
  ano: number;
  mes: number;
  autor: string;
  tipo: string;
  funcao: string;
  subfuncao: string;
  acao: string;
  favorecido: string;
  natureza_juridica: string;
  valor_recebido: number;
}

export interface EmendaPixMeta {
  sequencial: number;
  nome: string;
  descricao: string;
  unidade: string;
  quantidade: number;
  valor_custeio: number;
  valor_investimento: number;
  valor_recursos_proprios: number;
  valor_total: number;
  prazo_meses: number | null;
}

export interface EmendaPixRelatorioGestao {
  data: string;
  tipo: string;
  situacao: string;
  valor_executado: number;
  valor_pendente: number;
}

export interface EmendaPixPlano {
  codigo_plano_acao: string;
  codigo_emenda: string;
  ano: number;
  autor: string;
  situacao: string;
  situacao_plano_trabalho: string;
  motivo_impedimento: string;
  areas: string;
  objeto: string;
  valor_custeio: number;
  valor_investimento: number;
  valor_total: number;
  valor_empenhado: number;
  valor_executado?: number | null;
  valor_pendente?: number | null;
  data_inicio_execucao?: string | null;
  data_fim_execucao?: string | null;
  ultima_data_empenho: string | null;
  metas?: EmendaPixMeta[];
  relatorios_gestao?: EmendaPixRelatorioGestao[];
  pareceres?: { situacao: string; parecer: string }[];
}

export interface EmendaDiretaFederal {
  codigo: string;
  ano_emenda: string;
  tipo: string;
  autor: string;
  numero: string;
  funcao: string;
  subfuncao: string;
  programa: string;
  acao: string;
  localidade: string;
  valor_empenhado: number;
  valor_liquidado: number;
  valor_pago: number;
  valor_rp_inscrito: number;
  valor_rp_pago: number;
}

export interface EmendaParceriaFederal {
  codigo_emenda: string;
  ano: number;
  autor: string;
  codigo_parceria: string;
  situacao: string;
  ente_repassador: string;
  beneficiario: string;
  cnpj_beneficiario: string;
  objeto: string;
  inicio_execucao: string;
  fim_execucao: string;
  valor: number;
  funcao: string;
  itens_plano: { meta: string; etapa: string; item: string; valor: number }[];
}

export interface EmendaConvenioFederal {
  codigo_emenda: string;
  autor: string;
  tipo: string;
  funcao: string;
  subfuncao: string;
  data_publicacao: string;
  convenente: string;
  objeto: string;
  numero_convenio: string;
  valor: number;
}

export interface EmendaMunicipalItem {
  id: number;
  titulo: string;
  ano: number;
  data: string | null;
  ementa: string;
  autor_nome: string;
  parl_id: number | null;
  url_sapl: string;
}

export interface EmendaEstadualConvenio {
  demanda: string;
  ano: number;
  portfolio: string;
  obra: string;
  demandante: string;
  origem: string;
  origem_tipo: string;
  valor_estado: number;
  valor_demanda: number;
  data_assinatura: string;
  convenio: string;
  processo: string;
}

export interface EmendasData {
  atualizado_em: string;
  fontes: {
    cgu_portal_transparencia: string;
    transferegov_especiais: string;
    prefeitura_emendas_impositivas: string;
    transparencia_estadual_emendas: string;
    sapl_natal: string;
  };
  federal: {
    totais: {
      total_recebido_geral: number;
      total_recebido_2025_2026: number;
      total_recebido_2025: number;
      total_recebido_2026: number;
      qtd_repasses_geral: number;
      qtd_repasses_2025_2026: number;
      qtd_autores_2025_2026: number;
      qtd_favorecidos_2025_2026: number;
      pix_total_indicado_2025_2026: number;
      pix_total_empenhado_2025_2026: number;
      pix_qtd_2025_2026: number;
      pix_impedidas_2025_2026: number;
      parcerias_total: number;
      parcerias_qtd: number;
    };
    por_ano: { ano: number; total_recebido: number; qtd_repasses: number; qtd_autores: number }[];
    repasses: EmendaRepasseFederal[];
    diretas?: EmendaDiretaFederal[];
    pix_planos: EmendaPixPlano[];
    parcerias: EmendaParceriaFederal[];
    convenios: EmendaConvenioFederal[];
  };
  municipal: {
    total_emendas: number;
    total_individuais_vereadores: number;
    por_vereador: {
      id: number;
      nome: string;
      partido: string;
      foto: string | null;
      ativo: boolean;
      qtd_2025: number;
      qtd_2026: number;
      total: number;
    }[];
    itens: EmendaMunicipalItem[];
    portal_execucao_url: string;
  };
  estadual: {
    total_convenios_abertos: number;
    qtd_convenios_abertos: number;
    convenios: EmendaEstadualConvenio[];
    portal_oficial_url: string;
    dados_abertos_url: string;
  };
}

export interface EmendasResumoHome {
  total_federal_2025_2026: number;
  total_federal_historico: number;
  qtd_repasses_2025_2026: number;
  qtd_pix_2025_2026: number;
  total_pix_2025_2026: number;
  qtd_parcerias: number;
  qtd_municipais_impositivas: number;
  top_autores_federais_2025_2026: { autor: string; total: number; qtd: number }[];
  top_areas_2025_2026: { funcao: string; total: number }[];
}

export interface ResumoData {
  gestao: {
    id: string;
    legislatura_numero: number;
    titulo: string;
    periodo_dados: string;
    ultima_sessao: string | null;
  };
  kpis: KpisGerais;
  grupos: GrupoCatalogo[];
  temas: TemaCatalogo[];
  bairros: BairroResumo[];
  ruas_recorrentes: RuaRecorrente[];
  pedidos_repetidos_destaque?: PedidoRepetidoGrupo[];
  top_propositores: TopPropositor[];
  votacoes_destaque: Votacao[];
  partidos_ativos: [string, number][];
  gastos_resumo?: GastosResumoHome | null;
  emendas_resumo?: EmendasResumoHome | null;
}

export interface ComissaoParticipacao {
  sigla: string;
  nome: string;
  cargo: string;
  titular: boolean;
}

export interface PresencaMensal {
  mes: string;
  presente: number;
  total: number;
  pct: number;
}

export interface Vereador {
  id: number;
  autor_id: number | null;
  nome: string;
  nome_completo: string;
  sexo: string;
  ativo: boolean;
  partido: string;
  partido_nome: string;
  foto: string | null;
  email: string;
  telefone: string;
  site: string;
  biografia: string;
  cargo_mesa: string | null;
  comissoes: ComissaoParticipacao[];
  url_sapl: string;
  presenca: {
    sessoes_total: number;
    sessoes_ordem_dia_total?: number;
    presente_qualquer: number;
    presente_abertura: number;
    presente_ordem_dia: number;
    ausencias: number;
    justificativas_registradas: number;
    taxa_pct: number;
    taxa_abertura_pct?: number;
    taxa_ordem_dia_pct: number;
    taxa_uniao_pct?: number;
    primeira_presenca?: string | null;
    ultima_presenca?: string | null;
    meses_sem_presenca?: number;
    mensal: PresencaMensal[];
  };
  producao: {
    total_materias: number;
    grupos: GruposContagem;
    projetos_lei: number;
    requerimentos: number;
    emendas: number;
    pareceres: number;
    mocoes_indicacoes: number;
    outros: number;
    por_ano: Record<string, number>;
    top_temas: { slug: string; count: number }[];
    top_bairros: { bairro: string; count: number }[];
  };
  votacoes: {
    presente_ordem_dia_votacoes: number;
    votos_contrarios_declarados: number;
    abstencoes_declaradas: number;
  };
  gastos?: {
    total_geral: number;
    total_2025: number;
    total_2026: number;
    qtd_notas: number;
    meses_com_dados: number;
    media_mensal: number;
    posicao_ativos: number | null;
  };
  emendas_impositivas_qtd?: number;
}

export interface JustificativaItem {
  parlamentar_id: number;
  sessao_id: number;
  data: string | null;
  tipo: string;
  observacao: string;
}

export interface PautaItem {
  id: number;
  numero_ordem: number;
  sub_numero_ordem?: number;
  materia_id: number;
  titulo: string;
  sigla: string;
  ementa: string;
  autores_nomes: string[];
  autores_parl_ids: number[];
  turno?: number | null;
  tipo_votacao?: string;
  observacao: string;
  votado: boolean;
  resultado?: string | null;
  pdf: string | null;
  url_sapl: string;
}

export interface ExpedienteTexto {
  tipo: string;
  conteudo: string;
}

export type SessaoStatus = 'agendada' | 'em_andamento' | 'nao_iniciada' | 'realizada';

export interface Sessao {
  id: number;
  numero: number;
  tipo: string;
  titulo: string;
  data: string | null;
  data_fim?: string | null;
  hora_inicio: string;
  hora_fim?: string;
  iniciada?: boolean | null;
  finalizada?: boolean | null;
  publicar_pauta?: boolean;
  status?: SessaoStatus;
  tema_solene?: string | null;
  presentes_sessao: number[];
  presentes_ordem_dia: number[];
  justificativas: JustificativaItem[];
  pauta_ordem_dia?: PautaItem[];
  pauta_expediente?: PautaItem[];
  expediente_textos?: ExpedienteTexto[];
  ata_pdf: string | null;
  pauta_pdf: string | null;
  anexo_pdf?: string | null;
  url_video?: string | null;
  url_audio?: string | null;
  url_sapl: string;
}

export interface Votacao {
  id: number;
  data: string;
  sessao_id: number;
  sessao_titulo: string;
  ata_pdf: string | null;
  materia_id: number;
  materia_titulo: string;
  materia_sigla: string;
  materia_ementa: string;
  materia_autores: string[];
  materia_autores_parl_ids: number[];
  materia_url_sapl: string;
  materia_pdf: string | null;
  movimento: string;
  tipo_votacao: string;
  resultado: string;
  natureza: string;
  sim: number;
  nao: number;
  abstencoes: number;
  observacao: string;
  votos_sim_ids?: number[];
  votos_contrarios_ids: number[];
  abstencoes_ids: number[];
  presentes_ordem_dia_ids: number[];
  divergente: boolean;
  tema: string;
}

export interface PropostaItem {
  id: number;
  grupo: GrupoSlug;
  sigla: string;
  tipo: string;
  numero: number;
  ano: number;
  titulo: string;
  data: string | null;
  ementa: string;
  autores_nomes: string[];
  autores_parl_ids: number[];
  tema: string;
  bairro: string | null;
  rua?: string | null;
  tipo_pedido_slug?: string | null;
  tipo_pedido_label?: string | null;
  em_tramitacao: boolean;
  situacao: 'aprovado' | 'tramitacao' | 'rejeitado_vetado' | 'concluido';
  ultima_votacao: {
    votacao_id: number;
    data: string;
    resultado: string;
    sim: number;
    nao: number;
    abstencoes: number;
    observacao: string;
  } | null;
  pdf: string | null;
  url_sapl: string;
}

export interface MetadataData {
  gestao_id: string;
  atualizado_em: string;
  fonte_oficial: string;
  portal_camara: string;
  nota_metodologica: string;
  regras_grupos?: GrupoCatalogo[];
  contagens: KpisGerais;
  historico_sincronizacoes: {
    timestamp: string;
    sessoes: number;
    materias: number;
    votacoes: number;
    divergentes_identificadas: string;
  }[];
}

export interface AdminStatusResponse {
  backendAvailable: boolean;
  sync: {
    status: 'idle' | 'running' | 'success' | 'error';
    mode: string | null;
    startedAt: string | null;
    finishedAt: string | null;
    exitCode: number | null;
    logs: string[];
  };
  metadata: MetadataData | null;
  files: {
    name: string;
    sizeKb: number;
    updatedAt: string;
    url: string;
  }[];
}
