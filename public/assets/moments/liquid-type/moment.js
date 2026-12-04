/*
  liquid-type - a very large headline that behaves like a liquid under the pointer: wherever the pointer
  moves across it the letters ripple and stretch as if seen through water, and the ripple settles
  within about a second after the pointer stops or leaves, back to crisp type. It is one SVG filter
  (a turbulence map displacing the type) applied only while the ripple is alive and taken off again
  when it is spent, so the headline is plain text at rest and costs nothing then. No WebGL.
  Touch screens, screens under 640px wide, reduced motion, no script: plain type.

    <h1 data-moment="liquid-type">Software that thinks ahead</h1>

  The text stays selectable and the layout never changes, because the filter paints and never reflows.
*/
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mq = q => matchMedia(q).matches;

function mount(root) {
  if (mq('(prefers-reduced-motion: reduce)') || mq('(max-width: 639px)') || mq('(pointer: coarse)') || typeof SVGFEDisplacementMapElement === 'undefined') return;
  const strength = 0.9;
  const ns = 'http://www.w3.org/2000/svg';
  const id = 'mo-lt';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', '0'); svg.setAttribute('height', '0'); svg.setAttribute('aria-hidden', 'true');
  svg.style.cssText = 'position:absolute;pointer-events:none';
  svg.innerHTML = `<filter id="${id}" x="-5%" y="-20%" width="110%" height="140%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="0.006 0.013" numOctaves="1" seed="7" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="0" xChannelSelector="R" yChannelSelector="G"/></filter>`;
  document.body.append(svg);
  const turb = svg.querySelector('feTurbulence'), disp = svg.querySelector('feDisplacementMap');
  let energy = 0, raf = 0, on = false, lastX = 0, lastY = 0, hasLast = false, t0 = 0, px = 0.5;
  const apply = () => {
    const sc = Math.min(44, energy) * strength;
    if (sc < 0.6) { if (on) { root.style.filter = ''; on = false; } return false; }
    disp.setAttribute('scale', sc.toFixed(1));
    // the map drifts a little with the pointer's place and the clock, so the ripple flows rather than sits
    const dx = 0.006 + (px - 0.5) * 0.002, dy = 0.013 + Math.sin(t0 / 700) * 0.003;
    turb.setAttribute('baseFrequency', `${dx.toFixed(4)} ${dy.toFixed(4)}`);
    if (!on) { root.style.filter = `url(#${id})`; on = true; }
    return true;
  };
  const tick = now => {
    raf = 0;
    t0 = now;
    energy *= 0.93;
    if (apply()) raf = requestAnimationFrame(tick);
    else energy = 0;
  };
  const move = e => {
    const r = root.getBoundingClientRect();
    px = clamp((e.clientX - r.left) / r.width);
    if (hasLast) {
      const v = Math.hypot(e.clientX - lastX, e.clientY - lastY);
      // a fast pass pushes more
      energy = Math.min(44, energy + Math.min(9, v * 0.3) * 0.8);
    }
    lastX = e.clientX; lastY = e.clientY; hasLast = true;
    if (!raf) raf = requestAnimationFrame(tick);
  };
  root.addEventListener('pointermove', move, { passive: true });
  root.addEventListener('pointerleave', () => { hasLast = false; });
}

const el = document.querySelector('[data-moment="liquid-type"]');
if (el) mount(el);
