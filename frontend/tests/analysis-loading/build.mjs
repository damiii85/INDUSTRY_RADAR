import { build } from '../../node_modules/vite/dist/node/index.js'
import vue from '../../node_modules/@vitejs/plugin-vue/dist/index.mjs'
import { fileURLToPath } from 'node:url'
import { mkdirSync, writeFileSync } from 'node:fs'

const result = await build({
  configFile: false,
  root: fileURLToPath(new URL('../../', import.meta.url)),
  plugins: [{ name: 'isolated-auth', enforce: 'pre', resolveId(source) {
    if (source === '../auth' || source === './auth') return fileURLToPath(new URL('./auth.js', import.meta.url)).replaceAll('\\', '/')
  } }, vue()],
  resolve: { alias: { vue: fileURLToPath(new URL('../../node_modules/vue/dist/vue.esm-bundler.js', import.meta.url)) } },
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  build: { write: false, minify: true, cssCodeSplit: false,
    lib: { entry: fileURLToPath(new URL('./entry.js', import.meta.url)), name: 'LoadingCheck', formats: ['iife'] } },
})
const output = (Array.isArray(result) ? result : [result]).flatMap(item => item.output)
const js = output.filter(item => item.type === 'chunk').map(item => item.code).join('\n')
const css = output.filter(item => item.type === 'asset' && item.fileName.endsWith('.css')).map(item => item.source).join('\n')
const directory = new URL('../../../data/processed/analysis-loading/', import.meta.url)
mkdirSync(directory, { recursive: true })
writeFileSync(new URL('preview.html', directory), `<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI 분석 로딩 검증</title><style>:root{font-family:'Malgun Gothic',sans-serif;color:#142846;background:#f4f7fb}body{margin:0}*{box-sizing:border-box}${css}</style><div id="app"></div><script>${js.replaceAll('</script', '<\\/script')}</script></html>`)
console.log('Preview: data/processed/analysis-loading/preview.html?standalone')
