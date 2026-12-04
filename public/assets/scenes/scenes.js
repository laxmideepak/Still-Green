/*
  scenes.js - mounts the page's one big scene: links scenes.css and <id>/scene.css on the [data-big-scene]
  section, imports <id>/scene.js and calls its default export (el). <html> gets .sc-js at once
  and .sc-safe 2.5 s later (scenes.css shows the finished composition then if the scene is not live yet).
*/
const html = document.documentElement;
function css(href) {
  return new Promise(res => {
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href;
    l.onload = l.onerror = () => res();
    document.head.appendChild(l);
  });
}

async function start() {
  const el = document.querySelector('[data-big-scene]');
  if (!el) return;
  const id = el.dataset.bigScene;
  try {
    el.classList.add('sc');
    await Promise.all([css(new URL('scenes.css', import.meta.url).href), css(new URL(`${id}/scene.css`, import.meta.url).href)]);
    const mod = await import(new URL(`${id}/scene.js`, import.meta.url).href);
    mod.default(el);
  } catch (e) {
    console.warn(`scenes: ${id} failed: ${e.message}`);
    el.classList.add('is-rest');
  }
}

html.classList.add('sc-js');
setTimeout(() => html.classList.add('sc-safe'), 2500);
start();
