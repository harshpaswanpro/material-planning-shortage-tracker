// The page around the 3D world: intro, game panel, the answer in steps.
import { $, calm, makeStage, makeSound, veil } from './stage.js'
export const num = x => Math.round(x).toLocaleString('en-US'), clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x))
export const shuffle = (a, s) => a.map((x, i) => [Math.abs(Math.sin(i * 91.7 + s * 13.3) * 1e4 % 1), x]).sort((p, q) => p[0] - q[0]).map(x => x[1])
export function play(cfg) {
  const st = makeStage($('gl'), 'scene.jpg'), snd = makeSound($('sound')); let W = null, mode = 'intro', step = 0, turn = 0
  const tall = () => innerWidth < innerHeight, show = m => { for (const k of ['intro', 'play', 'story']) $(k).hidden = k !== m; $('fade').className = m; mode = m; $('dots').innerHTML = '' }
  const fly = (t = 1.5, v = cfg.views[mode](tall(), api)) => st.fly(v[0], v[1], v[2], t, v[3] ?? .1)
  const acts = (L, focus = true) => { $('acts').innerHTML = L.map(a => `<button class="${a[2] ?? ''}" ${a[3] ? 'disabled' : ''}>${a[0]}</button>`).join(''); [...$('acts').children].forEach((b, i) => b.onclick = L[i][1]); if (focus && L.length === 1) $('acts').firstChild.focus({ preventScroll: true }) }
  const api = {
    st, snd, tall, acts, get W() { return W }, get mode() { return mode }, get step() { return step },
    say: (h, m) => { $('head').innerHTML = h; $('msg').innerHTML = m ?? '' }, set: s => W?.set(s), fly: (v, t = 1.3) => st.fly(v[0], v[1], v[2], t, v[3] ?? .06),
    dials: L => $('dials').innerHTML = L.map(([l, v, u = '', part = null, red]) => `<div class="dial ${red ? 'red' : ''}"><span>${l}</span><b>${v}<small>${u}</small></b>${part === null ? '' : `<i><u style="width:${(100 * clamp(part)).toFixed(0)}%"></u></i>`}</div>`).join(''),
    html: h => { $('dials').innerHTML = h; return $('dials') }, dots: (n, i, ok) => $('dots').innerHTML = Array.from({ length: n }, (_, k) => `<i class="${k < ok.length ? ok[k] ? 'ok' : 'no' : k === i ? 'on' : ''}"></i>`).join(''),
    story: () => story(), again: () => begin()
  }
  function begin() { const go = () => { show('play'); fly(mode === 'intro' ? 1.4 : 0); cfg.game(api, turn++) }; mode === 'story' ? veil(() => { show('play'); fly(0); cfg.game(api, turn++) }) : go() }
  function story() { veil(() => { show('story'); step = 0; fly(0); page(0) }) }
  function page(t = 1.2) {
    const q = cfg.steps[step], last = step === cfg.steps.length - 1; $('num').textContent = q[0]; $('what').textContent = q[1]; $('txt').innerHTML = q[2]; $('stepno').textContent = `${step + 1} of ${cfg.steps.length}`; W?.set(q[3] ?? {}); if (q[4]) st.fly(...q[4](tall()), t, .06); else if (t) fly(t)
    $('sacts').innerHTML = `<button id="prev" ${step ? '' : 'disabled'}>Back</button><button class="go" id="nxt">${last ? cfg.replay ?? 'Play' : 'Next'}</button>${last ? `<a class="btn" href="https://github.com/harshpaswanpro/${cfg.repo}#readme">See the code</a><a class="btn" href="https://harshpaswanpro.github.io/">All projects</a>` : ''}`
    $('prev').onclick = () => { step--; page() }; $('nxt').onclick = () => { if (last) begin(); else { step++; page() } }; $('nxt').focus({ preventScroll: true })
  }
  let k = 0; st.frame = (n, dt) => { if ($('info').open || !W) return; W.frame?.(n, dt, calm); if (W.live !== false && ++k % 3 === 0) st.shadows() }
  st.resized = () => { if (W && st.home) mode === 'story' ? page(0) : fly(0) }; if (cfg.click) { st.click = r => mode === 'play' && cfg.click(api, r); st.hover = r => { st.gl.domElement.style.cursor = mode === 'play' && cfg.hover?.(api, r) ? 'pointer' : 'grab' } }
  $('start').onclick = begin; $('skip').onclick = story; $('about').onclick = () => $('info').showModal(); $('shut').onclick = () => $('info').close(); st.free = cfg.free ?? .5
  Promise.all([document.fonts.load('700 40px Head'), document.fonts.load('600 20px Body')]).catch(() => { }).finally(() => { if (st.gl) { W = cfg.world(api); st.scene(W.scene, cfg.look ?? {}) } st.start(); show('intro'); fly(0); if (W) { W.set(cfg.first ?? {}); st.bake(W.scene, W.room, cfg.bakeAt ?? [0, 1.5, 1], cfg.env ?? .7); st.shadows() } window.__ready = true })
  window.__go = { api, begin, story, to: i => { step = i; page(0) }, act: (i = 0) => $('acts').children[i].click(), warm: (n = 70) => { for (let i = 0; i < n; i++) W.frame?.(1e4 + i * 20, .03, false) } }
  return api
}
// a row of rounds with one right answer each
export function rounds(api, list, o) {
  let i = 0; const ok = []; const ask = () => { const r = list[i]; api.dots(list.length, i, ok); api.set(r.scene); api.say(r.head ?? `${o.name} ${i + 1} of ${list.length}`, r.msg); api.dials(r.dials); api.acts(o.choices.map((c, k) => [c[0], () => answer(k), c[1]]), false) }
  const answer = k => { const r = list[i], a = r.judge(k); ok.push(a.ok); api.dots(list.length, i, ok); a.ok ? api.snd.good() : api.snd.bad(); if (a.scene) api.set(a.scene); api.say(a.head, a.msg); api.dials(a.dials ?? r.dials); api.acts([[i === list.length - 1 ? 'See the result' : o.next ?? 'Next', () => { if (++i < list.length) ask(); else o.end(ok) }, 'go']]) }
  ask(); return { answer }
}
