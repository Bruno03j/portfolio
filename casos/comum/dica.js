// Dica rica: cartão que aparece ao passar o mouse (ou focar pelo teclado) num
// elemento com data-dica="tipo". Cada painel registra o que mostrar por tipo:
//   Dica.registrar('kpi', (dataset, elemento) => '<h4>…</h4>…')
// No toque a dica não abre: os cliques do painel continuam levando ao detalhe.
const Dica = (() => {
  const el = document.createElement('div');
  el.className = 'dica tn-tip';
  el.hidden = true;
  el.setAttribute('role', 'tooltip');
  document.body.appendChild(el);
  const fab = {};
  let alvo = null;

  const posicionar = (x, y) => {
    const w = el.offsetWidth, h = el.offsetHeight;
    let l = x + 16, t = y + 18;
    if (l + w > innerWidth - 8) l = Math.max(8, x - w - 16);
    if (t + h > innerHeight - 8) t = Math.max(8, y - h - 14);
    el.style.left = l + 'px';
    el.style.top = t + 'px';
  };
  const abrir = (t, x, y) => {
    if (t !== alvo) {
      alvo = t;
      let html = '';
      try { const f = fab[t.dataset.dica]; html = f ? f(t.dataset, t) : ''; } catch (e) { html = ''; }
      el.innerHTML = html;
      el.hidden = !html;
    }
    if (!el.hidden) posicionar(x, y);
  };
  const fechar = () => { alvo = null; el.hidden = true; };

  document.addEventListener('pointermove', e => {
    if (e.pointerType === 'touch') return;
    const t = e.target.closest && e.target.closest('[data-dica]');
    if (!t) { if (alvo) fechar(); return; }
    abrir(t, e.clientX, e.clientY);
  }, {passive: true});
  document.addEventListener('pointerdown', e => { if (e.pointerType === 'touch') fechar(); });
  document.addEventListener('click', () => { alvo = null; }, true);  // depois de um clique a página muda: refaz a dica
  document.documentElement.addEventListener('pointerleave', fechar);
  addEventListener('scroll', fechar, {passive: true});
  document.addEventListener('focusin', e => {
    const t = e.target.closest && e.target.closest('[data-dica]');
    if (!t) return;
    const r = t.getBoundingClientRect();
    abrir(t, r.left + Math.min(r.width / 2, 40), r.bottom);
  });
  document.addEventListener('focusout', fechar);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') fechar(); });

  const INICIAIS = ['j', 'f', 'm', 'a', 'm', 'j', 'j', 'a', 's', 'o', 'n', 'd'];
  // mini-gráfico de 12 meses: a = 2025 (tracejado), b = 2026 (cheio); marca = meses em destaque
  function mini(a, b, o) {
    o = o || {};
    const W = 340, H = 78, ml = 6, mr = 6, mt = 8, mb = 20;
    const ok = v => v !== null && v !== undefined && isFinite(v);
    const vs = [...a, ...b].filter(ok);
    if (!vs.length) return '';
    let lo = Math.min(...vs), hi = Math.max(...vs);
    if (lo === hi) { lo -= 1; hi += 1; }
    const X = k => ml + (W - ml - mr) * k / 11, Y = v => mt + (H - mt - mb) * (1 - (v - lo) / (hi - lo));
    const pts = s => s.map((v, k) => ok(v) ? `${X(k).toFixed(1)},${Y(v).toFixed(1)}` : '').filter(Boolean).join(' ');
    let g = '';
    // faixa de destaque só quando o período é parte do ano; com o ano todo ela vira ruído
    const marca = (o.marca || []).length < b.filter(ok).length ? (o.marca || []) : [];
    marca.forEach(k => { g += `<rect x="${X(k) - 12}" y="${mt}" width="24" height="${H - mt - mb}" fill="var(--acc)" opacity=".12"/>`; });
    g += `<polyline points="${pts(a)}" fill="none" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="4 3"/>`;
    g += `<polyline points="${pts(b)}" fill="none" stroke="var(--acc)" stroke-width="3"/>`;
    b.forEach((v, k) => { if (ok(v)) g += `<circle cx="${X(k)}" cy="${Y(v)}" r="${marca.includes(k) ? 4 : 2.5}" fill="var(--acc)"/>`; });
    INICIAIS.forEach((m, k) => { g += `<text x="${X(k)}" y="${H - 4}" text-anchor="middle">${m}</text>`; });
    return `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${g}</svg><div class="leg">${o.legenda || '━ 2026 · ┄ 2025'}</div>`;
  }
  // tabela de duas ou três colunas: [rótulo, valor, valor2?]
  const tabela = linhas => '<table>' + linhas.map(l => `<tr><td>${l[0]}</td><td>${l[1]}</td>${l.length > 2 ? `<td>${l[2]}</td>` : ''}</tr>`).join('') + '</table>';

  return {registrar: (tipo, f) => { fab[tipo] = f; }, mini, tabela, fechar};
})();
