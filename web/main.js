import { play, num } from './case.js'
import { deck } from './scene.js'
const Q = [[['Forging 01', 43.0, 3], ['Forging 03', 83.2, 1]], [['Forging 05', 19.7, 4], ['Casting 05', 81.4, 1]], [['Electronic 06', 21.4, 3], ['Valve 10', 43.1, 2]], [['Forging 05', 19.7, 4], ['Forging 09', 50.6, 2]], [['Forging 10', 50.5, 1], ['Electronic 06', 21.4, 3]]], kind = p => p[0].split(' ')[0].toLowerCase(), sc = p => p[1] * p[2]
play({
  repo: 'material-planning-shortage-tracker', world: deck, look: { exposure: 1.0, bloom: .24, threshold: 1.25, vignette: .55 }, env: .7, bakeAt: [0, 2, 2], first: { n: 3, now: true }, replay: 'Chase the late parts',
  views: { intro: t => t ? [[1.6, 2.4, 9.4], [0, .2, 0], 56] : [[1.5, 1.9, 7.2], [-1.85, 1.95, 0], 50], play: t => t ? [[.8, 2.6, 9.6], [0, -.1, 0], 57] : [[.9, 2.1, 7.4], [0, 1.35, 0], 52], story: t => t ? [[-1.2, 2.4, 9.4], [0, 0, 0], 56] : [[-1.4, 1.9, 7.4], [2.0, 1.9, 0], 50] },
  game(api) {
    let i = 0; const ok = [], kinds = []; api.set({ n: 0 })
    const ask = () => { api.dots(5, i, ok); const e = api.html(Q[i].map((p, k) => `<button class="lt" data-k="${k}"><b>${p[0]}</b><span><strong>${p[2]}</strong> week${p[2] > 1 ? 's' : ''} late</span><span><strong>₹${num(p[1], 1)}</strong> crore waiting</span></button>`).join('')); api.say(i ? 'Which one now?' : 'Two late parts, one phone call', i ? `Call ${i + 1} of 5.` : 'You can chase one supplier today. The orders that wait for a part have a value, and the part has a delay. Which one do you call?'); api.acts([], false); e.querySelectorAll('.lt').forEach(b => b.onclick = () => take(+b.dataset.k)) }
    const take = k => { const p = Q[i], good = sc(p[k]) > sc(p[1 - k]), a = p[+(sc(p[1]) > sc(p[0]))]; ok.push(good); api.dots(5, i, ok); kinds.push(kind(p[k])); api.set({ n: kinds.length, kinds }); good ? api.snd.good() : api.snd.tone([300, 260]); api.html(p.map((q, j) => `<div class="lt r ${q === a ? 'top' : ''}"><b>${q[0]}${j === k ? ' (your call)' : ''}</b><span>${num(q[1], 1)} × ${q[2]} = <strong>${num(sc(q), 0)}</strong></span></div>`).join('')); api.say(good ? 'Good call' : 'The other one mattered more', `Value waiting times weeks late: ${num(sc(a), 0)} against ${num(Math.min(sc(p[0]), sc(p[1])), 0)}.`); api.acts([[i === 4 ? 'See the result' : 'Next', () => { i++; i < 5 ? ask() : end() }, 'go']]) }
    const end = () => { const n = ok.filter(Boolean).length; api.dials([['Good calls', n, ' of 5', n / 5]]); api.say(n === 5 ? 'All five right' : `${n} of 5 right`, 'Neither the biggest order nor the longest delay is enough alone. Multiply the two and the list sorts itself. But a better plan needs far fewer calls.'); api.acts([['See the answer', api.story, 'go'], ['Play again', api.again]]) }
    ask()
  },
  steps: [
    ['24%', 'of orders ship on time', 'Each machine needs about 35 bought parts. If each part is on time 96 times in 100, all 35 are on time only about 24 times in 100. One late seal stops the shipment.', { n: 4, now: true }],
    ['5 of 16', 'suppliers miss 15% of their dates or more', 'The worst one, for forgings, is on time 61% of the time. It needs four more weeks than it promises.', { n: 2, now: true }],
    ['24% to 49%', 'by planning with the real dates', 'I replaced each promised date with what the supplier did in the past. On-time orders doubled, and stock rose by only 4%.', { n: 4 }],
    ['66%', 'with two calls a week on top', 'The tracker ranks late parts by value waiting times weeks late. Chasing the top two each week cuts short parts from 60 to 16.', { n: 5 }],
    ['300', 'simulated futures', 'I tested each plan on the same 300 futures, with 36 orders worth ₹1,249 crore. All of it is invented, no real company’s data. A call to a supplier may also work less often than I assumed.', { n: 5 }]]
})
