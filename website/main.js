(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  const yr = $('#yr'); if (yr) yr.textContent = new Date().getFullYear();

  // Scroll progress + nav state
  const bar = $('#progress'), nav = $('#nav');
  let ticking = false;
  const onScroll = () => {
    const h = document.documentElement;
    const max = h.scrollHeight - h.clientHeight;
    if (bar) bar.style.transform = `scaleX(${max > 0 ? h.scrollTop / max : 0})`;
    if (nav) nav.classList.toggle('scrolled', h.scrollTop > 20);
    ticking = false;
  };
  addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  // Reveal on scroll
  const io = new IntersectionObserver(entries => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
  }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
  $$('.reveal').forEach(el => io.observe(el));

  // Hero: fan the photo cards out, then follow the pointer
  const art = $('#heroArt');
  if (art) {
    setTimeout(() => art.classList.add('fan'), reduce ? 0 : 350);
    if (!reduce && matchMedia('(pointer:fine)').matches) {
      const cards = $$('.card', art);
      const hero = $('.hero');
      hero.addEventListener('pointermove', e => {
        const r = hero.getBoundingClientRect();
        const nx = (e.clientX - r.left) / r.width - 0.5;
        const ny = (e.clientY - r.top) / r.height - 0.5;
        cards.forEach(c => {
          const d = parseFloat(c.dataset.depth || 1);
          c.style.setProperty('--px', `${(nx * 18 * d).toFixed(1)}px`);
          c.style.setProperty('--py', `${(ny * 14 * d).toFixed(1)}px`);
        });
      });
      hero.addEventListener('pointerleave', () => cards.forEach(c => { c.style.setProperty('--px', '0px'); c.style.setProperty('--py', '0px'); }));
    }
  }

  // Feature cards: spotlight follows the pointer
  $$('.feat').forEach(f => f.addEventListener('pointermove', e => {
    const r = f.getBoundingClientRect();
    f.style.setProperty('--mx', `${e.clientX - r.left}px`);
    f.style.setProperty('--my', `${e.clientY - r.top}px`);
  }));

  // Magnetic buttons
  if (!reduce && matchMedia('(pointer:fine)').matches) {
    $$('.magnetic').forEach(b => {
      b.addEventListener('pointermove', e => {
        const r = b.getBoundingClientRect();
        const x = (e.clientX - r.left - r.width / 2) * 0.18;
        const y = (e.clientY - r.top - r.height / 2) * 0.28;
        b.style.transform = `translate(${x}px, ${y}px)`;
      });
      b.addEventListener('pointerleave', () => { b.style.transform = ''; });
    });
  }

  // Theme switcher with gentle auto-cycle until the visitor picks one
  const tabs = $$('.theme-tabs button');
  const imgs = $$('#themeStage img');
  const show = name => {
    tabs.forEach(t => { const on = t.dataset.theme === name; t.classList.toggle('on', on); t.setAttribute('aria-selected', on); });
    imgs.forEach(i => i.classList.toggle('show', i.dataset.theme === name));
  };
  let cycle = null, idx = 0;
  tabs.forEach(t => t.addEventListener('click', () => { clearInterval(cycle); cycle = null; show(t.dataset.theme); }));
  const stage = $('#themeStage');
  if (stage && !reduce) {
    new IntersectionObserver(([e]) => {
      if (e.isIntersecting && cycle === null && !stage.dataset.stopped) {
        cycle = setInterval(() => { idx = (idx + 1) % tabs.length; show(tabs[idx].dataset.theme); }, 2600);
      } else if (!e.isIntersecting && cycle) { clearInterval(cycle); cycle = null; }
    }, { threshold: 0.4 }).observe(stage);
    tabs.forEach(t => t.addEventListener('click', () => { stage.dataset.stopped = '1'; }));
  }

  // Count-up stats
  const counters = $$('[data-count]');
  const cio = new IntersectionObserver(entries => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const el = e.target, to = +el.dataset.count, suf = el.dataset.suffix || '';
      cio.unobserve(el);
      if (reduce || to === 0) { el.textContent = to + suf; continue; }
      const t0 = performance.now(), dur = 1400;
      const step = now => {
        const p = Math.min(1, (now - t0) / dur), v = Math.round(to * (1 - Math.pow(1 - p, 3)));
        el.textContent = v + suf;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
  }, { threshold: 0.6 });
  counters.forEach(c => cio.observe(c));

  // FAQ: smooth open/close
  $$('details').forEach(d => {
    const s = $('summary', d), body = $('p', d);
    if (!s || !body || reduce) return;
    s.addEventListener('click', e => {
      e.preventDefault();
      if (d.open) {
        const h = body.offsetHeight;
        body.animate([{ height: h + 'px', opacity: 1 }, { height: '0px', opacity: 0 }], { duration: 280, easing: 'ease' })
          .onfinish = () => { d.open = false; };
      } else {
        d.open = true;
        const h = body.offsetHeight;
        body.animate([{ height: '0px', opacity: 0 }, { height: h + 'px', opacity: 1 }], { duration: 320, easing: 'cubic-bezier(.2,.8,.2,1)' });
      }
    });
  });
})();
