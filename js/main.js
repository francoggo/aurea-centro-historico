(() => {
  'use strict';
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const WA = '526692494147';
  const wa = (t) => `https://wa.me/${WA}?text=${encodeURIComponent(t)}`;
  // Idioma: en/ carga js/i18n-en.js (generado con DeepL por tools/translate.py) antes de este archivo.
  const EN = document.documentElement.lang === 'en', BASE = EN ? '../' : '';
  const t = (s, v = {}) => ((window.I18N && window.I18N[s]) || s).replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '');

  /* ---------- preloader ---------- */
  const pre = $('#preloader');
  const done = () => { pre.classList.add('is-done'); document.body.classList.add('is-loaded'); };
  window.addEventListener('load', () => setTimeout(done, 500));
  setTimeout(done, 3000);
  $('#year').textContent = new Date().getFullYear();

  /* ---------- header, progress, fab (un solo handler con rAF) ---------- */
  const header = $('#header'), bar = $('#progress'), fab = $('#fab'), heroContent = $('.hero__content');
  let sTick = false, docH = 1, vh = innerHeight;
  const measure = () => { docH = Math.max(1, document.documentElement.scrollHeight - innerHeight); vh = innerHeight; };
  const onScroll = () => {
    sTick = false; const y = scrollY;
    header.classList.toggle('is-scrolled', y > 40);
    bar.style.transform = `scaleX(${Math.min(1, y / docH)})`;
    fab.classList.toggle('is-on', y > vh * .7);
    if (!reduce) {
      if (y < vh) heroContent.style.transform = `translate3d(0,${y * .16}px,0)`;
    }
  };
  addEventListener('scroll', () => { if (!sTick) { sTick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  addEventListener('resize', () => { measure(); onScroll(); });
  addEventListener('load', measure); measure(); onScroll();

  /* ---------- scroll suave (Lenis) + GSAP ScrollTrigger sincronizados ---------- */
  let lenis = null;
  if (!reduce && window.Lenis && window.gsap && window.ScrollTrigger) {
    gsap.registerPlugin(ScrollTrigger);
    lenis = new Lenis({ lerp: .1, smoothWheel: true });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add((t) => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
    /* anclas internas respetando el header fijo (scroll-padding-top: 90px) */
    $$('a[href^="#"]').forEach(a => a.addEventListener('click', (e) => {
      const id = a.getAttribute('href');
      if (id.length < 2) return;
      const target = $(id); if (!target) return;
      e.preventDefault();
      /* las imágenes con lazy-load cambian la altura de la página: reintenta hasta cuadrar */
      const go = (n) => lenis.scrollTo(target, { offset: -90, onComplete: () => { if (n < 3 && Math.abs(target.getBoundingClientRect().top - 90) > 4) go(n + 1); } });
      go(0);
    }));
    /* diálogos: pausar el scroll de la página y dejar scrollear su contenido */
    $$('dialog').forEach(d => {
      d.setAttribute('data-lenis-prevent', '');
      new MutationObserver(() => d.open ? lenis.stop() : lenis.start()).observe(d, { attributes: true, attributeFilter: ['open'] });
    });

    /* títulos: revelado palabra por palabra (máscara + subida), respetando <em> */
    const splitWords = (node) => [...node.childNodes].forEach(n => {
      if (n.nodeType === 3) {
        const f = document.createDocumentFragment();
        n.textContent.split(/(\s+)/).forEach(p => {
          if (!p) return;
          if (/^\s+$/.test(p)) { f.appendChild(document.createTextNode(' ')); return; }
          const w = document.createElement('span'), i = document.createElement('span');
          w.className = 'w'; i.className = 'wi'; i.textContent = p; w.appendChild(i); f.appendChild(w);
        });
        n.replaceWith(f);
      } else if (n.nodeType === 1) splitWords(n);
    });
    $$('.panel h2:not(.visually-hidden)').forEach(h => {
      h.setAttribute('aria-label', h.textContent.replace(/\s+/g, ' ').trim());
      splitWords(h);
      const words = $$('.wi', h);
      words.forEach(w => w.setAttribute('aria-hidden', 'true'));
      gsap.from(words, { yPercent: 115, duration: 1, ease: 'power3.out', stagger: .05, scrollTrigger: { trigger: h, start: 'top 88%', once: true } });
    });

    /* galerías: entrada escalonada de cada miniatura */
    $$('.mosaic, .interiors, .archive').forEach(ul => gsap.from($$('li', ul), {
      y: 46, opacity: 0, duration: .9, ease: 'power3.out', stagger: .08,
      scrollTrigger: { trigger: ul, start: 'top 88%', once: true }
    }));

    addEventListener('load', () => ScrollTrigger.refresh());
  }

  /* botones magnéticos (adaptado de React Bits "Magnet"): el botón sigue sutilmente al cursor */
  if (!reduce && matchMedia('(hover:hover) and (pointer:fine)').matches) {
    $$('.btn').forEach(b => {
      b.addEventListener('pointermove', (e) => {
        const r = b.getBoundingClientRect();
        b.style.setProperty('--tx', ((e.clientX - r.left - r.width / 2) * .22).toFixed(1) + 'px');
        b.style.setProperty('--ty', ((e.clientY - r.top - r.height / 2) * .32).toFixed(1) + 'px');
      });
      b.addEventListener('pointerleave', () => { b.style.removeProperty('--tx'); b.style.removeProperty('--ty'); });
    });
  }

  /* mobile nav */
  const burger = $('#burger'), nav = $('#nav');
  const setNav = (o) => { nav.classList.toggle('is-open', o); burger.setAttribute('aria-expanded', o); };
  burger.addEventListener('click', () => setNav(!nav.classList.contains('is-open')));
  $$('a', nav).forEach(a => a.addEventListener('click', () => setNav(false)));

  /* active link */
  const links = $$('a', nav);
  const secMap = { inicio: 'inicio', memoria: 'inicio', historia: 'historia', overview: 'historia', experiencia: 'historia', modelos: 'modelos', ubicacion: 'ubicacion', dossier: 'dossier' };
  const spy = new IntersectionObserver((es) => es.forEach(e => {
    if (!e.isIntersecting) return;
    const id = secMap[e.target.id];
    links.forEach(l => l.classList.toggle('is-on', l.getAttribute('href') === '#' + id));
  }), { rootMargin: '-45% 0px -50% 0px' });
  Object.keys(secMap).forEach(id => { const el = document.getElementById(id); if (el) spy.observe(el); });

  /* ---------- reveal + counters ---------- */
  const io = new IntersectionObserver((es) => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('is-in'); io.unobserve(e.target);
    $$('[data-count]', e.target).forEach(count);
  }), { threshold: .14 });
  $$('.reveal').forEach((el, i) => { el.style.setProperty('--d', (i % 5) * .08 + 's'); io.observe(el); });
  function count(el) {
    const to = +el.dataset.count; if (reduce) { el.textContent = to; return; }
    const t0 = performance.now(), dur = 1600;
    const tick = (t) => { const p = Math.min((t - t0) / dur, 1); el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  const mapIO = new IntersectionObserver((es) => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('is-in'); mapIO.disconnect(); } }), { threshold: .3 });
  mapIO.observe($('#map'));
  new IntersectionObserver((es) => es.forEach(e => e.target.classList.toggle('is-live', e.isIntersecting)), { threshold: .05 }).observe($('#map'));
  const centerMap = () => { const m = $('#map'); if (m.scrollWidth > m.clientWidth + 4) m.scrollLeft = m.scrollWidth * .487 - m.clientWidth / 2; };
  addEventListener('load', centerMap);

  /* ---------- hero: luz que sigue al cursor (solo repinta mientras se mueve) ---------- */
  const hero = $('#inicio'), col = $('.hero__img--color');
  let tx = .5, ty = .55, cx = .5, cy = .55, rad = 0, tr = 0, raf = 0, heroOn = true, touched = false;
  const big = () => Math.max(hero.clientWidth, hero.clientHeight) * .34;
  const paint = () => {
    cx += (tx - cx) * .16; cy += (ty - cy) * .16; rad += (tr - rad) * .12;
    col.style.setProperty('--mx', (cx * 100).toFixed(2) + '%'); col.style.setProperty('--my', (cy * 100).toFixed(2) + '%'); col.style.setProperty('--rad', rad.toFixed(1) + 'px');
    raf = (Math.abs(tx - cx) > .0006 || Math.abs(ty - cy) > .0006 || Math.abs(tr - rad) > .5) ? requestAnimationFrame(paint) : 0;
  };
  const kick = () => { if (!raf && heroOn) raf = requestAnimationFrame(paint); };
  if (reduce) { col.style.setProperty('--rad', '3000px'); }
  else {
    hero.addEventListener('pointermove', (e) => {
      touched = true; const r = hero.getBoundingClientRect();
      tx = (e.clientX - r.left) / r.width; ty = (e.clientY - r.top) / r.height; tr = big(); kick();
      $('#heroHint').style.opacity = 0;
    }, { passive: true });
    // sin cursor (táctil) o si nadie lo mueve: la luz se enciende sola, una vez, y se queda quieta
    setTimeout(() => { if (!touched) { tx = .5; ty = .55; tr = big() * 2.1; kick(); } }, 1800);
    new IntersectionObserver((es) => { heroOn = es[0].isIntersecting; if (!heroOn && raf) { cancelAnimationFrame(raf); raf = 0; } }).observe(hero);
  }

  /* ---------- marco dorado: tilt ---------- */
  const fr = $('#frameWrap');
  if (fr && !reduce && matchMedia('(hover:hover)').matches) {
    fr.addEventListener('pointermove', (e) => { const r = fr.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5; fr.style.transform = `perspective(900px) rotateY(${x * 8}deg) rotateX(${-y * 8}deg)`; });
    fr.addEventListener('pointerleave', () => fr.style.transform = '');
  }

  /* ---------- comparador antes / después ---------- */
  const cmp = $('#compare'), hdl = $('#compareHandle');
  const setPos = (p) => { p = Math.max(0, Math.min(100, p)); cmp.style.setProperty('--pos', p + '%'); hdl.setAttribute('aria-valuenow', Math.round(p)); };
  let drag = false;
  const move = (e) => { const r = cmp.getBoundingClientRect(); setPos((e.clientX - r.left) / r.width * 100); };
  cmp.addEventListener('pointerdown', (e) => { drag = true; cmp.setPointerCapture(e.pointerId); move(e); });
  cmp.addEventListener('pointermove', (e) => drag && move(e));
  cmp.addEventListener('pointerup', () => drag = false);
  hdl.addEventListener('keydown', (e) => { const v = +hdl.getAttribute('aria-valuenow'); if (e.key === 'ArrowLeft') setPos(v - 5); if (e.key === 'ArrowRight') setPos(v + 5); });
  // demostración inicial
  new IntersectionObserver((es, o) => { if (es[0].isIntersecting && !reduce) { o.disconnect(); let t0; const a = (t) => { t0 ??= t; const p = (t - t0) / 1800; if (p < 1 && !drag) { setPos(50 + Math.sin(p * Math.PI * 2) * 22 * (1 - p)); requestAnimationFrame(a); } }; requestAnimationFrame(a); } }, { threshold: .6 }).observe(cmp);

  /* ---------- overview: video / antes y después ---------- */
  $$('[data-ov]').forEach(b => b.addEventListener('click', () => {
    $$('[data-ov]').forEach(x => { x.classList.toggle('is-on', x === b); x.setAttribute('aria-pressed', x === b); });
    $$('[data-ov-pane]').forEach(p => p.hidden = p.dataset.ovPane !== b.dataset.ov);
    if (b.dataset.ov !== 'video') $('[data-ov-pane=video] video')?.pause();
    window.ScrollTrigger?.refresh();
  }));

  /* ---------- experiencia: tabs + estados de la terraza ---------- */
  const tabs = $$('.tabs [role=tab]'), panes = $$('.pane');
  const show = (k) => { tabs.forEach(t => t.setAttribute('aria-selected', t.dataset.tab === k)); panes.forEach(p => p.classList.toggle('is-on', p.dataset.pane === k)); };
  tabs.forEach(t => t.addEventListener('click', () => show(t.dataset.tab)));
  tabs.forEach((t, i) => t.addEventListener('keydown', (e) => { if (e.key === 'ArrowRight') tabs[(i + 1) % tabs.length].click(), tabs[(i + 1) % tabs.length].focus(); if (e.key === 'ArrowLeft') tabs[(i + tabs.length - 1) % tabs.length].click(), tabs[(i + tabs.length - 1) % tabs.length].focus(); }));
  const roof = $('#roofImg');
  $$('.moods button').forEach(b => b.addEventListener('click', () => {
    $$('.moods button').forEach(x => x.classList.toggle('is-on', x === b));
    roof.style.opacity = 0; setTimeout(() => { roof.src = b.dataset.roof; roof.onload = () => roof.style.opacity = 1; }, 250);
  }));

  /* ---------- modelos ---------- */
  const M = [
    { k: 'parota', n: 'Parota', m2: 45, r: 1, bg: '#fff5ec', d: ['Sala / comedor', 'Cocina', 'Área de lavado', '1 recámara', '1 baño'] },
    { k: 'wurzel', n: 'Wurzel', m2: 53, r: 1, bg: '#e6d4be', d: ['Sala / comedor', 'Cocina', 'Área de lavado', '1 recámara', '1 baño'] },
    { k: 'diana', n: 'Diana', m2: 57, r: 1, bg: '#d9c0bb', d: ['Sala / comedor', 'Cocina', 'Área de lavado', '1 recámara', '1 baño'] },
    { k: 'porthole', n: 'Porthole', m2: 58, r: 1, bg: '#b28b86', d: ['Sala / comedor', 'Cocina', 'Cuarto de lavado', '1 recámara', '1.5 baños'] },
    { k: 'deco', n: 'Deco', m2: 60, r: 1, bg: '#fff5eb', d: ['Sala / comedor', 'Cocina', 'Cuarto de lavado', '1 recámara', '1.5 baños'] },
    { k: 'art', n: 'Art', m2: 63, r: 1, bg: '#fff5eb', d: ['Sala / comedor', 'Cocina', 'Área de lavado', '1 recámara', '1.5 baños'] },
    { k: 'mondini', n: 'Mondini', m2: 67, r: 2, bg: '#b28b86', d: ['Sala / comedor', 'Cocina', 'Área de lavado', '2 recámaras', '2 baños'] },
    { k: 'schmidt', n: 'Schmidt', m2: 69, r: 2, bg: '#b28b86', d: ['Sala / comedor', 'Cocina', '2 recámaras', '2 baños', 'Cuarto de lavado'] },
    { k: 'cevallos', n: 'Cevallos', m2: 69, r: 2, bg: '#b28b86', d: ['Sala / comedor', 'Cocina', '2 recámaras', '2 baños', 'Cuarto de lavado'] },
    { k: 'freeman', n: 'Freeman', m2: 73, r: 2, bg: '#d9c0bb', d: ['Sala / comedor', 'Cocina', '2 recámaras', '2 baños', 'Cuarto de lavado'] },
    { k: 'mosaico', n: 'Mosaico', m2: 81, r: 2, bg: '#e6d4be', d: ['Sala / comedor', 'Cocina', '2 recámaras', '2 baños', 'Patio central'] },
    { k: 'goldschmidt', n: 'Goldschmidt', m2: 95, r: 2, bg: '#e6d4bc', d: ['Sala / comedor', 'Cocina', '2 recámaras', '1.5 baños'] },
    { k: 'delOro', n: 'Del Oro', sub: 'Penthouse', m2: 148, r: 3, ph: true, bg: '#a9b594', d: ['Sala', 'Comedor', 'Cocina', '3 recámaras', '3.5 baños', 'Terraza privada con vista'] }
  ];
  const modal = $('#modal');
  const openModel = (m) => {
    $('#mPlan').style.setProperty('--bg', m.bg); $('#mImg').src = `${BASE}assets/img/plans/${m.k}.webp`; $('#mImg').alt = t('Plano del modelo {modelo}', { modelo: m.n });
    $('#mTitle').textContent = m.n + (m.sub ? ' ' + m.sub : ''); $('#mM2').textContent = m.m2 + ' m²';
    $('#mList').innerHTML = m.d.map(x => `<li>${t(x)}</li>`).join('');
    $('#mCta').href = wa(t('Hola, quiero la ficha técnica del modelo {modelo} ({m2} m²) de ÁUREA Centro Histórico.', { modelo: m.n + (m.sub ? ' ' + m.sub : ''), m2: m.m2 }));
    modal.showModal();
  };

  /* ---------- modelos: un modelo a la vez, elegido con un clic ---------- */
  const stage = $('#mstage'), mtabs = $('#mtabs'), stImg = $('#mstageImg');
  const idx = M.map((_, i) => i).filter(i => !M[i].ph);
  mtabs.innerHTML = idx.map(i => `<button type="button" data-i="${i}" aria-pressed="false">${M[i].n} · ${M[i].m2} m²</button>`).join('');
  const tabBtns = $$('button', mtabs);
  let cur = idx[0], filter = 'all', max = 95;
  const ok = (i) => (filter === 'all' || String(M[i].r) === filter) && M[i].m2 <= max;
  const anim = (el, from, delay = 0, dur = 700) => { if (!reduce && el.animate) el.animate([{ opacity: 0, transform: from }, { opacity: 1, transform: 'none' }], { duration: dur, delay, easing: 'cubic-bezier(.2,.7,.2,1)', fill: 'backwards' }); };
  const showModel = (i, dir = 1) => {
    cur = i; const m = M[i], list = idx.filter(ok), pos = list.indexOf(i);
    tabBtns.forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.i === i)));
    stage.style.setProperty('--bg-m', m.bg);
    stImg.src = `${BASE}assets/img/plans/${m.k}.webp`; stImg.alt = t('Plano del modelo {modelo}', { modelo: m.n });
    anim(stImg, `translateX(${dir * 70}px) scale(.94)`, 0, 800);
    $('#mstageCount').textContent = `${String(pos + 1).padStart(2, '0')} / ${String(list.length).padStart(2, '0')}`;
    $('#mstageName').textContent = m.n; anim($('#mstageName'), 'translateY(30px)', 120);
    $('#mstageM2').textContent = m.m2 + ' m²'; anim($('#mstageM2'), 'translateY(24px)', 200);
    const lis = $('#mstageList');
    lis.innerHTML = m.d.map(x => `<li>${t(x)}</li>`).join('');
    $$('li', lis).forEach((li, k) => anim(li, 'translateY(16px)', 260 + k * 70, 600));
  };
  const step = (d) => { const list = idx.filter(ok); if (!list.length) return; const p = Math.max(0, list.indexOf(cur)); showModel(list[(p + d + list.length) % list.length], d); };
  $('#mstagePrev').addEventListener('click', () => step(-1));
  $('#mstageNext').addEventListener('click', () => step(1));
  $('#mstageMore').addEventListener('click', () => openModel(M[cur]));
  mtabs.addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; const i = +b.dataset.i; if (i !== cur) showModel(i, i > cur ? 1 : -1); });
  const applyFilters = () => {
    tabBtns.forEach(b => { b.hidden = !ok(+b.dataset.i); });
    const list = idx.filter(ok);
    $('#cardsEmpty').hidden = list.length > 0; stage.hidden = list.length === 0;
    if (list.length && !list.includes(cur)) showModel(list[0], 1);
  };
  $$('.chips button').forEach(b => b.addEventListener('click', () => { $$('.chips button').forEach(x => x.classList.toggle('is-on', x === b)); filter = b.dataset.f; applyFilters(); }));
  $('#range').addEventListener('input', (e) => { max = +e.target.value; $('#rangeOut').textContent = max; applyFilters(); });
  showModel(cur, 0);
  applyFilters();

  const closeOnBackdrop = (d) => d.addEventListener('click', (e) => { if (e.target === d) d.close(); });
  closeOnBackdrop(modal); $('#modalX').addEventListener('click', () => modal.close());

  /* lightbox */
  const lb = $('#lightbox');
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-lb]'); if (!b) return;
    $('#lbImg').src = b.dataset.lb; $('#lbImg').alt = b.dataset.cap || ''; $('#lbCap').textContent = b.dataset.cap || ''; lb.showModal();
  });
  closeOnBackdrop(lb); $('#lbX').addEventListener('click', () => lb.close());

  /* ---------- mapa: puntos, rutas y lista ---------- */
  const setPoi = (k) => {
    $$('.poi[data-poi]').forEach(p => p.classList.toggle('is-on', p.dataset.poi === k));
    $$('.route').forEach(r => r.classList.toggle('is-on', r.dataset.poi === k));
    $$('#poi li').forEach(l => l.classList.toggle('is-on', l.dataset.poi === k));
  };
  const bindPoi = (els) => els.forEach(el => {
    ['mouseenter', 'focus', 'click'].forEach(ev => el.addEventListener(ev, () => setPoi(el.dataset.poi)));
  });
  bindPoi($$('#poi li'));
  // El mapa SVG (≈180 KB) vive en assets/map.svg y se inserta aquí para mantener ligero el HTML.
  const slot = $('#mapsvg[data-src]');
  if (slot) {
    fetch(slot.dataset.src).then(r => r.ok ? r.text() : Promise.reject(r.status)).then(svg => {
      slot.outerHTML = svg;
      const pois = $$('.poi[data-poi]');
      bindPoi(pois);
      pois.forEach(el => el.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPoi(el.dataset.poi); } }));
      centerMap();
    }).catch(() => {});
  }
  $('#map').addEventListener('mouseleave', () => setPoi(null));
  $('#poi').addEventListener('mouseleave', () => setPoi(null));

  /* ---------- dossier: WhatsApp y correo obligatorios ---------- */
  // api/dossier.php avisa a info@aureacentrohistorico.mx y le manda el dossier a la persona.
  const DOSSIER_ENDPOINT = BASE + 'api/dossier.php';
  const dm = $('#dossierModal'), dform = $('#dossierForm'), dnote = $('#dossierNote');
  $('#dossierBtn').addEventListener('click', () => { dnote.textContent = ''; dm.showModal(); });
  $('#dmX').addEventListener('click', () => dm.close());
  closeOnBackdrop(dm);
  dform.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = dform.nombre.value.trim(), tel = dform.whatsapp.value.replace(/\D/g, ''), mail = dform.email.value.trim();
    const nameOk = name.length >= 2, telOk = tel.length >= 10, mailOk = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(mail);
    dform.nombre.classList.toggle('is-bad', !nameOk); dform.whatsapp.classList.toggle('is-bad', !telOk); dform.email.classList.toggle('is-bad', !mailOk);
    if (!nameOk || !telOk || !mailOk) { dnote.textContent = t('Escribe tu nombre, un WhatsApp de 10 dígitos y un correo válido.'); return; }
    if (!DOSSIER_ENDPOINT) { dnote.textContent = t('El envío no está disponible en este momento.'); return; }
    dnote.textContent = t('Enviando…');
    try {
      const r = await fetch(DOSSIER_ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nombre: name, whatsapp: tel, email: mail, empresa: dform.empresa.value, origen: EN ? 'dossier ÁUREA (EN)' : 'dossier ÁUREA', lang: EN ? 'en' : 'es' }) });
      const res = await r.json().catch(() => ({}));
      if (r.status === 429) { dnote.textContent = t('Recibimos varias solicitudes desde tu conexión. Intenta más tarde o escríbenos por WhatsApp.'); return; }
      if (!r.ok || !res.ok) throw new Error(res.error || 'HTTP ' + r.status);
      dform.reset(); dnote.textContent = t('¡Listo! Te enviamos el dossier a tu correo. Si no lo ves, revisa tu carpeta de spam.');
    } catch (err) { dnote.textContent = t('No pudimos enviarlo. Intenta de nuevo en unos minutos.'); }
  });
})();
