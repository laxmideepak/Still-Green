/*
  scenes/lib.js - helpers for the big scene. A scene is a function of the scroll position, drawn with
  transforms and opacity only; the page always scrolls natively.

  scene(root, spec)     the held stage. While motion is allowed, root gets .is-live: the section is two
                        screens tall, the stage sticks for one, and spec.update(p, ctx) runs whenever the
                        smoothed progress p (0 at the top of the hold, 1 at its end) changes.
                        Otherwise root gets .is-rest and spec.rest(ctx) clears the scene's inline styles.
                        spec: enter(ctx) on every move to live, measure(ctx) after enter and on
                        resize, update(p, ctx), rest(ctx). ctx = { root, stage, phone, vw, vh, p }.
  seg(p, a, b, e)       0 before a, 1 after b, eased between (linear without e).
  split(el) / unsplit(el)  wrap el's words in <span class="w"> (el keeps its text as aria-label) / put it back.
  fitLine(el, w, opts)  the font size at which el's text fits one line in width w.
*/
const rq = matchMedia('(prefers-reduced-motion: reduce)');
const pq = matchMedia('(max-width: 767px)');
const prq = matchMedia('print');   // printing (or saving a PDF): the scene shows its finished composition
const reduced = () => rq.matches;
const phone = () => pq.matches;
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const easeOut = t => 1 - Math.pow(1 - t, 3);
export const seg = (p, a, b, e) => { const t = clamp((p - a) / (b - a)); return e ? e(t) : t; };

/* ------------------------------------------------------------------ the held stage */
const TAU = 0.07;   // seconds of smoothing
export function scene(root, spec = {}) {
  const stageEl = root.querySelector(':scope > .sc__stage') || root.firstElementChild;
  const ctx = { root, stage: stageEl, phone: false, vw: 0, vh: 0, p: 0 };
  let live = false, raf = 0, target = 0, shown = -1, last = 0, near = true, top = 0, range = 1;

  const measure = () => {
    ctx.vw = window.innerWidth; ctx.vh = window.innerHeight;
    const r = root.getBoundingClientRect();
    top = r.top + window.scrollY; range = Math.max(1, r.height - ((live && stageEl && stageEl.offsetHeight) || ctx.vh));   // the stage sticks for the section less its own height
  };
  const progress = () => clamp((window.scrollY - top) / range);
  const step = now => {
    raf = 0;
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 1 / 60; last = now;
    let p = ctx.p + (target - ctx.p) * (1 - Math.exp(-dt / TAU));
    if (Math.abs(target - p) < 0.0006) p = target;
    if (p !== shown) {
      ctx.p = p; shown = p;
      try { spec.update(p, ctx); } catch (e) { console.error('scene', root.dataset.bigScene, e); }
    }
    if (p !== target) raf = requestAnimationFrame(step); else last = 0;
  };
  const tick = () => { if (!live) return; target = progress(); if (!raf && (target !== shown || shown < 0)) raf = requestAnimationFrame(step); };
  const onScroll = () => { if (near) tick(); };
  const remeasure = () => { try { spec.measure(ctx); } catch (e) { console.error('scene measure', root.dataset.bigScene, e); } };
  const onResize = () => { if (!live) return; measure(); remeasure(); shown = -1; tick(); };

  const toRest = () => {
    if (live) { live = false; window.removeEventListener('scroll', onScroll); window.removeEventListener('resize', onResize); if (raf) cancelAnimationFrame(raf); raf = 0; }
    root.classList.remove('is-live'); root.classList.add('is-rest');
    try { spec.rest(ctx); } catch (e) { console.error('scene rest', e); }
  };
  const toLive = () => {
    root.classList.remove('is-rest'); root.classList.add('is-live');
    live = true; shown = -1; last = 0;
    measure();
    try { spec.enter(ctx); } catch (e) { console.error('scene enter', root.dataset.bigScene, e); }
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onResize);
    target = progress(); ctx.p = target; shown = -1;
    step(performance.now());
  };
  const fits = () => !reduced() && !prq.matches && window.innerHeight >= 420;
  const build = () => {
    ctx.phone = phone();
    if (!fits()) { toRest(); return; }
    measure();
    toLive();
    remeasure(); shown = -1; tick();
    if (document.fonts && document.fonts.status !== 'loaded') document.fonts.ready.then(() => { if (live) { measure(); remeasure(); shown = -1; tick(); } });
  };
  // the stage runs only while the section is within a screen of the viewport
  new IntersectionObserver(es => {
    near = es[es.length - 1].isIntersecting;
    if (near) { measure(); tick(); }
  }, { rootMargin: '100% 0px' }).observe(root);
  let t = 0;
  const onMedia = () => { clearTimeout(t); t = setTimeout(() => { toRest(); build(); }, 60); };
  rq.addEventListener('change', onMedia);
  pq.addEventListener('change', onMedia);
  // print: the section goes to rest (the finished composition, in the page's flow) and goes live again afterwards
  window.addEventListener('beforeprint', () => { clearTimeout(t); toRest(); });
  window.addEventListener('afterprint', onMedia);
  build();
}

/* ------------------------------------------------------------------ text */
export function split(el) {
  const text = el.textContent.replace(/\s+/g, ' ').trim();
  el.setAttribute('aria-label', text);
  el.dataset.split = 'words';
  const frag = document.createDocumentFragment();
  const out = [];
  text.split(' ').forEach((w, i) => {
    if (i) frag.appendChild(document.createTextNode(' '));
    const ws = document.createElement('span'); ws.className = 'w'; ws.setAttribute('aria-hidden', 'true');
    ws.textContent = w; out.push(ws);
    frag.appendChild(ws);
  });
  el.replaceChildren(frag);
  return out;
}
export function unsplit(el) {
  if (!el || !el.dataset.split) return;
  el.textContent = el.getAttribute('aria-label') || el.textContent;
  el.removeAttribute('aria-label'); delete el.dataset.split;
}
/** the font size (px) at which el's text fits one line in width w */
export function fitLine(el, w, { min = 24, max = 200 } = {}) {
  el.style.fontSize = max + 'px';
  el.style.whiteSpace = 'nowrap';
  const need = el.scrollWidth;
  const size = clamp(Math.floor(max * (w / Math.max(1, need))), min, max);
  el.style.fontSize = size + 'px';
  return size;
}
