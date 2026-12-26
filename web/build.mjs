import { build } from 'esbuild'
import { readFileSync, writeFileSync } from 'fs'
import { pathToFileURL } from 'url'
const p = (await import(pathToFileURL('web/page.js'))).default, r = await build({ entryPoints: ['web/main.js'], bundle: true, minify: true, write: false, format: 'iife', loader: { '.json': 'json' } })
const font = (n, f) => `@font-face{font-family:${n};font-weight:300 900;font-display:swap;src:url(data:font/woff2;base64,${readFileSync(`web/fonts/${f}.woff2`, 'base64')}) format("woff2")}`
const v = { ...p, url: `https://harshpaswanpro.github.io/${p.slug}/`, css: font('Head', 'head') + font('Body', 'body') + readFileSync('web/base.css', 'utf8') + `:root{${p.theme}}` + readFileSync('web/case.css', 'utf8') + (p.css ?? ''), js: r.outputFiles[0].text.replace(/<\/script/g, '<\\/script') }
writeFileSync('docs/index.html', readFileSync('web/template.html', 'utf8').replace(/\{\{(\w+)\}\}/g, (_, k) => v[k] ?? ''))
