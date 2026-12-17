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
    const st = $('#storage');
    if (st) {
      const fill = $('#stFill'), txt = $('#stText'), note = $('#stNote'), total = 1284;
      const done = () => { fill.style.width = '100%'; txt.textContent = '1,284 / 1,284'; st.classList.add('freed'); note.innerHTML = '<span class="warn">●</span> Sorted into 2019 › Jan to Dec'; };
      if (reduce) done();
      else setTimeout(() => {
        const t0 = performance.now(), dur = 2600;
        const step = now => {
          const p = Math.max(0, Math.min(1, (now - t0) / dur)), e = 1 - Math.pow(1 - p, 2);
          fill.style.width = (e * 100).toFixed(1) + '%';
          txt.textContent = `${Math.round(e * total).toLocaleString()} / 1,284`;
          if (p < 1) requestAnimationFrame(step); else done();
        };
        requestAnimationFrame(step);
      }, 1500);
    }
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
        const p = Math.max(0, Math.min(1, (now - t0) / dur)), v = Math.round(to * (1 - Math.pow(1 - p, 3)));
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

// Magical star trail that follows the mouse (desktop only, off for reduced motion)
(() => {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !matchMedia('(pointer:fine)').matches) return;
  const cv = document.createElement('canvas');
  cv.className = 'sparkle-canvas';
  cv.setAttribute('aria-hidden', 'true');
  document.body.appendChild(cv);
  const ctx = cv.getContext('2d');
  let W = 0, H = 0, dpr = 1;
  const size = () => {
    dpr = Math.min(2, devicePixelRatio || 1);
    W = innerWidth; H = innerHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  size(); addEventListener('resize', size);

  const colors = ['#ffd35a', '#ff8fb4', '#ffffff', '#b9a4ff', '#8fd3ff'];
  const parts = [];
  let last = null, running = false;

  const star = (x, y, r, rot) => {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.beginPath();
    for (let i = 0; i < 4; i++) {
      ctx.lineTo(0, -r); ctx.quadraticCurveTo(0, 0, r, 0);
      ctx.rotate(Math.PI / 2);
    }
    ctx.closePath(); ctx.fill(); ctx.restore();
  };

  const spawn = (x, y, n) => {
    for (let i = 0; i < n; i++) {
      parts.push({
        x: x + (Math.random() - .5) * 6, y: y + (Math.random() - .5) * 6,
        vx: (Math.random() - .5) * 1.2, vy: Math.random() * .8 + .2,
        r: Math.random() * 5 + 3, rot: Math.random() * Math.PI, vr: (Math.random() - .5) * .2,
        life: 1, decay: Math.random() * .018 + .014,
        c: colors[(Math.random() * colors.length) | 0], dot: Math.random() < .35
      });
    }
    if (parts.length > 220) parts.splice(0, parts.length - 220);
    if (!running) { running = true; requestAnimationFrame(tick); }
  };

  addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    const x = e.clientX, y = e.clientY;
    const d = last ? Math.hypot(x - last.x, y - last.y) : 0;
    last = { x, y };
    if (d > 2) spawn(x, y, Math.min(3, 1 + (d / 18) | 0));
  }, { passive: true });
  addEventListener('pointerdown', e => { if (e.pointerType === 'mouse') spawn(e.clientX, e.clientY, 14); });

  function tick() {
    ctx.clearRect(0, 0, W, H);
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      p.x += p.vx; p.y += p.vy; p.vy += .03; p.rot += p.vr; p.life -= p.decay;
      if (p.life <= 0) { parts.splice(i, 1); continue; }
      ctx.globalAlpha = p.life;
      ctx.fillStyle = p.c;
      ctx.shadowColor = p.c; ctx.shadowBlur = 8;
      if (p.dot) { ctx.beginPath(); ctx.arc(p.x, p.y, p.r * .3 * p.life + .6, 0, 6.283); ctx.fill(); }
      else star(p.x, p.y, p.r * p.life, p.rot);
    }
    ctx.globalAlpha = 1;
    if (parts.length) requestAnimationFrame(tick); else running = false;
  }
})();

// Demo videos: pick the right size, play only while on screen
(() => {
  const small = matchMedia('(max-width: 800px)').matches;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.querySelectorAll('video.autovid').forEach(v => {
    v.src = small ? v.dataset.srcSmall : v.dataset.srcLarge;
    if (reduce) { v.controls = true; return; }
    new IntersectionObserver(([e]) => {
      if (e.isIntersecting) v.play().catch(() => { v.controls = true; });
      else v.pause();
    }, { threshold: 0.35 }).observe(v);
  });
})();

// Click a video or screenshot to see it enlarged
(() => {
  const targets = document.querySelectorAll('video.autovid, .shot img, #themeStage');
  if (!targets.length) return;
  const box = document.createElement('div');
  box.className = 'lightbox';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.innerHTML = '<button class="lb-close" aria-label="Close">×</button><div class="lb-body"></div>';
  document.body.appendChild(box);
  const body = box.querySelector('.lb-body');
  let lastFocus = null;

  const open = el => {
    lastFocus = document.activeElement;
    body.innerHTML = '';
    if (el.tagName === 'VIDEO') {
      const v = document.createElement('video');
      v.src = el.dataset.srcLarge || el.currentSrc;
      v.poster = el.poster; v.controls = true; v.playsInline = true; v.loop = true; v.muted = true;
      v.currentTime = el.currentTime || 0;
      body.appendChild(v);
      el.pause();
      v.play().catch(() => {});
      box.dataset.from = 'video';
      box._src = el;
    } else {
      const img = el.tagName === 'IMG' ? el : el.querySelector('img.show') || el.querySelector('img');
      const i = document.createElement('img');
      i.src = img.currentSrc || img.src; i.alt = img.alt;
      body.appendChild(i);
      box.dataset.from = 'img';
      box._src = null;
    }
    box.classList.add('open');
    document.documentElement.classList.add('lb-lock');
    box.querySelector('.lb-close').focus();
  };
  const close = () => {
    if (!box.classList.contains('open')) return;
    const v = body.querySelector('video');
    if (v && box._src) { box._src.currentTime = v.currentTime; box._src.play().catch(() => {}); }
    box.classList.remove('open');
    document.documentElement.classList.remove('lb-lock');
    setTimeout(() => { if (!box.classList.contains('open')) body.innerHTML = ''; }, 300);
    if (lastFocus) lastFocus.focus();
  };

  targets.forEach(el => {
    el.classList.add('zoomable');
    el.setAttribute('tabindex', '0');
    el.setAttribute('title', 'Click to enlarge');
    el.addEventListener('click', e => { if (e.target.closest('.theme-tabs')) return; open(el); });
    el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(el); } });
  });
  box.addEventListener('click', e => { if (e.target === box || e.target.classList.contains('lb-close') || e.target === body) close(); });
  addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
})();
