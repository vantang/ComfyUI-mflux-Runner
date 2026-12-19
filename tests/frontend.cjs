// Load the installed ComfyUI frontend with in-memory API fixtures, never a live server.
// Run from the repository root. The schema comes from tests/isolated.py --schema-out.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const [staticDir, schemaFile, preview, screenshot] = process.argv.slice(2)
assert(staticDir && schemaFile, 'Expected a ComfyUI static directory and a schema JSON file')
assert.equal(Boolean(preview), Boolean(screenshot), 'Supply both preview and screenshot paths')
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'))
const files = dir => fs.readdirSync(dir).filter(n => n.endsWith('.json')).sort().map(n => path.join(dir, n))
const root = path.resolve(staticDir)
const flows = files('example_workflows')
const apps = files('extras/apps')
const templates = read('extras/Runner-templates.json').templates
const origin = 'https://runner.invalid'
const fixtures = {
  '/api/object_info': read(schemaFile),
  '/api/users': {storage: 'server', migrated: true},
  '/api/settings': {
    'Comfy.TutorialCompleted': true, 'Comfy.Locale': 'en',
    'Comfy.WelcomeScreen.ShowOnStartup': false, 'Comfy.VueNodes.Enabled': false,
    'Comfy.NodeBadge.NodeSourceBadgeMode': 'None'
  },
  '/api/default_workflow': {version: 0.4, last_node_id: 0, last_link_id: 0, links: [], nodes: [], groups: []},
  '/internal/files/input': [],
  '/api/workflow_templates': {'ComfyUI-mflux-Runner': flows.map(f => path.basename(f, '.json'))},
  '/api/system_stats': {
    system: {
      os: 'darwin', comfyui_version: '0.49.2', required_frontend_version: '1.61.21',
      installed_templates_version: '0.11.139', required_templates_version: '0.11.139',
      python_version: '3.12.11', pytorch_version: '2.13.0', argv: [], ram_total: 34359738368,
      ram_free: 17179869184, embedded_python: false
    }, devices: []
  },
  '/api/extensions': [], '/api/embeddings': [], '/api/models': [], '/api/userdata': [],
  '/api/queue': {queue_running: [], queue_pending: []},
  '/api/prompt': {exec_info: {queue_remaining: 0}},
  '/api/jobs': {jobs: [], pagination: {offset: 0, limit: 10, total: 0, has_more: false}},
  '/api/global_subgraphs': [], '/api/subgraphs': []
}

async function verify() {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || undefined, headless: true,
    args: ['--disable-gpu', '--disable-background-networking', '--disable-component-update', '--disable-sync']
  })
  try {
    const context = await browser.newContext({
      offline: true, serviceWorkers: 'block', locale: 'en-US',
      viewport: {width: 1790, height: 1240}, deviceScaleFactor: 1.5
    })
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    // Every request is served from local files or a deterministic stub.
    await context.route('**/*', async route => {
      const url = new URL(route.request().url())
      const key = decodeURIComponent(url.pathname)
      if (url.origin !== origin) return route.fulfill({json: key === '/api/features' ? {} : []})
      if (key === '/api/prompt' && route.request().method() === 'POST') errors.push('Unexpected queue request')
      if (Object.hasOwn(fixtures, key)) return route.fulfill({json: fixtures[key]})
      const file = path.resolve(root, '.' + (key === '/' ? '/index.html' : key))
      if (file.startsWith(root + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()) {
        return route.fulfill({path: file})
      }
      if (key.endsWith('.css')) return route.fulfill({contentType: 'text/css', body: ''})
      if (key === '/api/view' && preview && url.searchParams.get('filename') === 'comparison.png') {
        return route.fulfill({path: preview, contentType: 'image/png'})
      }
      return route.fulfill({json: key.includes('userdata') || key.includes('models') ? [] : {}})
    })
    await page.addInitScript(() => {
      window.WebSocket = class extends EventTarget {
        static OPEN = 1
        static CLOSED = 3
        static CONNECTING = 0
        readyState = 0
        constructor() {
          super()
          setTimeout(() => {
            this.readyState = 1
            this.dispatchEvent(new Event('open'))
            const status = {type: 'status', data: {status: {exec_info: {queue_remaining: 0}}, sid: 'local'}}
            this.dispatchEvent(new MessageEvent('message', {data: JSON.stringify(status)}))
          }, 50)
        }
        send() {}
        close() {}
      }
    })
    await page.goto(origin + '/', {waitUntil: 'domcontentloaded'})
    await page.waitForFunction(() => window.comfyAPI?.app?.app?.canvas &&
      window.LiteGraph?.registered_node_types?.RunnerGenerate)
    for (const t of templates) {
      const graph = JSON.parse(t.data)
      const info = await page.evaluate(g => {
        const app = window.comfyAPI.app.app
        app.graph.clear()
        app.canvas._deserializeItems(g, {})
        const loaded = app.graph._nodes
        return {
          types: loaded.map(n => n.type).sort(),
          links: app.graph.serialize().links.length,
          control: loaded.filter(n => n.type === 'RunnerGenerate')
            .map(n => n.widgets.find(w => w.name === 'control_after_generate').value)
        }
      }, graph)
      assert.deepEqual(info.types, graph.nodes.map(n => n.type).sort(), t.name)
      assert.equal(info.links, graph.links.length, t.name)
      if (t.name.startsWith('Runner 07 ')) assert.deepEqual(info.control, ['fixed', 'fixed'])
    }
    console.log('Template insertions verified', templates.length)
    for (const file of [...apps, ...flows]) {
      const name = path.basename(file)
      const id = name.slice(0, 2)
      const result = await page.evaluate(async ({canvas, name}) => {
        const app = window.comfyAPI.app.app
        await app.loadGraphData(canvas, true, true, name)
        const output = (await app.graphToPrompt()).output
        const controls = app.graph._nodes.flatMap(n => (n.widgets || [])
          .filter(w => w.name === 'control_after_generate').map(w => w.value))
        return {output, controls, missing: app.graph._nodes.filter(n => n.has_errors).map(n => n.type)}
      }, {canvas: read(file), name})
      assert.deepEqual(result.missing, [], name)
      if (['06', '08'].includes(id)) assert.deepEqual(result.controls, ['fixed', 'fixed'], name)
      for (const item of Object.values(result.output)) delete item._meta
      assert.deepEqual(result.output, read('extras/api/' + id + '.json'), name)
      console.log('Front end → API OK', name)
    }
    if (preview) {
      await page.evaluate(() => {
        const app = window.comfyAPI.app.app
        app.canvas.ds.scale = 1
        app.canvas.ds.offset[0] = 84
        app.canvas.ds.offset[1] = 88
        app.nodeOutputs['22'] = {images: [{filename: 'comparison.png', subfolder: '', type: 'temp'}]}
        app.canvas.setDirty(true, true)
      })
      await page.waitForFunction(() => window.comfyAPI.app.app.graph.getNodeById('22').imgs?.[0]?.naturalWidth > 0)
      await page.evaluate(() => document.fonts.ready)
      await page.waitForTimeout(400)
      await page.screenshot({path: screenshot, clip: {x: 65, y: 85, width: 1710, height: 700}})
    }
    assert.deepEqual(errors, [])
    console.log('All offline UI checks passed')
  } finally {
    await browser.close()
  }
}
verify().catch(error => {console.error(error); process.exitCode = 1})
