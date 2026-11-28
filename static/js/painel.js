/*
 * Gráficos interativos do painel (estilo painel de BI).
 *
 * - Mouse: passar sobre a barra mostra a legenda; clicar filtra o painel.
 * - Toque: o primeiro toque mostra a legenda; tocar de novo na mesma barra filtra.
 * - Teclado: Tab foca o gráfico, setas percorrem as barras, Enter filtra, Esc fecha a legenda.
 * - Clicar no item que já está filtrado remove o filtro.
 * Os números exatos também ficam numa tabela abaixo de cada gráfico.
 */
(function () {
  'use strict';
  if (!window.Chart) return;

  const dados = JSON.parse(document.getElementById('dados-graficos').textContent);
  const estilo = getComputedStyle(document.documentElement);
  const cor = (nome) => estilo.getPropertyValue(nome).trim();
  const semMovimento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const semHover = window.matchMedia('(hover: none)').matches;
  const numero = new Intl.NumberFormat('pt-BR');
  const decimal = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

  if (semHover) {
    document.querySelectorAll('.instrucao-grafico').forEach((el) => {
      el.textContent = 'Toque em uma barra para ver o número. Toque de novo para filtrar o painel.';
    });
  }

  // Mantém a posição da página ao aplicar um filtro.
  const CHAVE_ROLAGEM = 'sentinela:rolagem';
  try {
    const salva = sessionStorage.getItem(CHAVE_ROLAGEM);
    if (salva) { sessionStorage.removeItem(CHAVE_ROLAGEM); window.scrollTo(0, Number(salva)); }
  } catch (e) { /* armazenamento indisponível: segue sem restaurar */ }

  function irParaFiltro(alteracoes) {
    const params = new URLSearchParams(window.location.search);
    params.delete('pagina');
    Object.entries(alteracoes).forEach(([chave, valor]) => {
      if (valor === null) params.delete(chave); else params.set(chave, valor);
    });
    try { sessionStorage.setItem(CHAVE_ROLAGEM, String(window.scrollY)); } catch (e) { /* ignora */ }
    window.location.search = params.toString();
  }

  function comTransparencia(hex, alfa) {
    const h = hex.replace('#', '');
    const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
    return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alfa})`;
  }

  function descrever(item) {
    const texto = `${numero.format(item.total)} ${item.total === 1 ? 'proposição' : 'proposições'}`;
    return `${texto} · ${decimal.format(item.pct)}% do recorte`;
  }

  Chart.defaults.font.family = cor('--fonte');
  Chart.defaults.color = cor('--texto-suave');
  Chart.defaults.borderColor = cor('--linha');
  Chart.defaults.locale = 'pt-BR';
  if (semMovimento) Chart.defaults.animation = false;

  const legenda = {
    backgroundColor: cor('--superficie'),
    borderColor: cor('--linha'),
    borderWidth: 1,
    titleColor: cor('--texto'),
    bodyColor: cor('--texto-suave'),
    titleFont: { weight: '600' },
    padding: 10,
    cornerRadius: 8,
    displayColors: false,
    caretSize: 5,
  };

  const configuracoes = {
    temas: { horizontal: true, cor: () => cor('--primaria'), filtro: (i) => ({ tema: i.codigo }), limpar: { tema: null } },
    etapas: { horizontal: false, cor: (i) => cor(`--etapa-${i.codigo}`), filtro: (i) => ({ etapa: i.codigo }), limpar: { etapa: null } },
    meses: { horizontal: false, cor: () => cor('--destaque'), filtro: (i) => ({ inicio: i.inicio, fim: i.fim }), limpar: { inicio: null, fim: null } },
  };

  Object.entries(configuracoes).forEach(([id, conf]) => {
    const canvas = document.getElementById(`grafico-${id}`);
    const grafico = dados[id];
    if (!canvas || !grafico || !grafico.itens.length) return;
    const itens = grafico.itens;
    const haSelecao = itens.some((i) => i.selecionado);
    const anuncio = document.getElementById(`anuncio-${id}`);

    const aplicar = (indice) => {
      const item = itens[indice];
      irParaFiltro(item.selecionado ? conf.limpar : conf.filtro(item));
    };

    let ultimoToque = 0;
    let tocado = null;
    canvas.addEventListener('touchstart', () => { ultimoToque = Date.now(); }, { passive: true });

    const chart = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: itens.map((i) => i.rotulo),
        datasets: [{
          data: itens.map((i) => i.total),
          backgroundColor: itens.map((i) => (haSelecao && !i.selecionado ? comTransparencia(conf.cor(i), 0.3) : conf.cor(i))),
          hoverBackgroundColor: itens.map((i) => conf.cor(i)),
          borderRadius: 4,
        }],
      },
      options: {
        indexAxis: conf.horizontal ? 'y' : 'x',
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false, axis: conf.horizontal ? 'y' : 'x' },
        plugins: {
          legend: { display: false },
          tooltip: {
            ...legenda,
            callbacks: {
              title: (ctx) => itens[ctx[0].dataIndex].rotulo,
              label: (ctx) => descrever(itens[ctx.dataIndex]),
              footer: (ctx) => (itens[ctx[0].dataIndex].selecionado ? 'Filtro ativo: clique para remover' : ''),
            },
            footerColor: cor('--destaque'),
            footerFont: { weight: '500' },
          },
        },
        scales: {
          x: { grid: { display: conf.horizontal }, ticks: { precision: 0 } },
          y: { grid: { display: !conf.horizontal }, beginAtZero: true, ticks: { precision: 0 } },
        },
        onHover: (evento, ativos) => { evento.native.target.style.cursor = ativos.length ? 'pointer' : 'default'; },
        onClick: (evento, ativos) => {
          if (!ativos.length) return;
          const indice = ativos[0].index;
          // No toque, o primeiro toque só mostra a legenda; o segundo, na mesma barra, filtra.
          if (ultimoToque && Date.now() - ultimoToque < 800 && tocado !== indice) {
            tocado = indice;
            mostrar(indice);
            return;
          }
          aplicar(indice);
        },
      },
    });

    // Teclado: setas, Home/End, Enter/Espaço e Esc.
    let atual = Math.max(0, itens.findIndex((i) => i.selecionado));
    const mostrar = (indice) => {
      atual = (indice + itens.length) % itens.length;
      const ativo = [{ datasetIndex: 0, index: atual }];
      const meta = chart.getDatasetMeta(0).data[atual];
      chart.setActiveElements(ativo);
      chart.tooltip.setActiveElements(ativo, { x: meta.x, y: meta.y });
      chart.update(semMovimento ? 'none' : undefined);
      if (anuncio) anuncio.textContent = `${itens[atual].rotulo}: ${descrever(itens[atual])}.`;
    };
    const esconder = () => {
      chart.setActiveElements([]);
      chart.tooltip.setActiveElements([], { x: 0, y: 0 });
      chart.update(semMovimento ? 'none' : undefined);
    };
    canvas.addEventListener('focus', () => mostrar(atual));
    canvas.addEventListener('blur', esconder);
    canvas.addEventListener('keydown', (e) => {
      const teclas = {
        ArrowDown: () => mostrar(atual + 1), ArrowRight: () => mostrar(atual + 1),
        ArrowUp: () => mostrar(atual - 1), ArrowLeft: () => mostrar(atual - 1),
        Home: () => mostrar(0), End: () => mostrar(itens.length - 1),
        Enter: () => aplicar(atual), ' ': () => aplicar(atual), Escape: esconder,
      };
      if (teclas[e.key]) { e.preventDefault(); teclas[e.key](); }
    });
  });
})();
