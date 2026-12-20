// Load the installed ComfyUI frontend with in-memory API fixtures, never a live server.
// Run from the repository root. The schema comes from tests/isolated.py --schema-out.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const read = file => JSON.parse(fs.readFileSync(file, 'utf8'))
const files = dir => fs.readdirSync(dir).filter(n => n.endsWith('.json')).sort().map(n => path.join(dir, n))

async function withFrontend({staticDir, schemaFile, preview, manager}, verify) {
  assert(staticDir && schemaFile, 'Expected a ComfyUI static directory and a schema JSON file')
  const root = path.resolve(staticDir)
  const flows = files('example_workflows')
  const features = manager ? {extension: {manager: {supports_v4: true, supports_csrf_post: true}}} : {}
  const origin = 'https://runner.invalid'
  const fixtures = {
    '/api/features': features,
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
        python_version: '3.12.11', pytorch_version: '2.13.0', argv: manager ? ['--enable-manager'] : [], ram_total: 34359738368,
        ram_free: 17179869184, embedded_python: false
      }, devices: manager ? [{
        type: 'mps', name: 'mps', index: null, vram_total: 34359738368, vram_free: 17179869184,
        torch_vram_total: 0, torch_vram_free: 0
      }] : []
    },
    '/api/extensions': [], '/api/embeddings': [], '/api/models': [], '/api/userdata': [],
    '/api/queue': {queue_running: [], queue_pending: []},
    '/api/prompt': {exec_info: {queue_remaining: 0}},
    '/api/jobs': {jobs: [], pagination: {offset: 0, limit: 10, total: 0, has_more: false}},
    '/api/global_subgraphs': [], '/api/subgraphs': []
  }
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
      if (manager && url.origin === origin && key === '/fixture/banner.png') {
        return route.fulfill({path: path.resolve('assets/banner.png'), contentType: 'image/png'})
      }
      const response = manager?.response(key)
      if (response !== undefined) return route.fulfill({json: response})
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
    await page.addInitScript(flags => {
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
            const featureFlags = {type: 'feature_flags', data: flags}
            this.dispatchEvent(new MessageEvent('message', {data: JSON.stringify(featureFlags)}))
          }, 50)
        }
        send() {}
        close() {}
      }
    }, features)
    await page.goto(origin + '/', {waitUntil: 'domcontentloaded'})
    await page.waitForFunction(() => window.comfyAPI?.app?.app?.canvas &&
      window.LiteGraph?.registered_node_types?.RunnerGenerate)
    await verify(page, fixtures['/api/object_info'])
    assert.deepEqual(errors, [])
  } finally {
    await browser.close()
  }
}

module.exports = {withFrontend, files, read}
