// Exercise the installed Manager panel offline. The pack and Registry responses
// are test fixtures. Never install, update or query a live Registry here.
const assert = require('node:assert/strict')
const path = require('node:path')
const { withFrontend, read } = require('./browser.cjs')
const args = process.argv.slice(2)
const [staticDir, schemaFile, screenshots] = args.filter(arg => arg !== '--probe-metal')
// Mirror the published field format. Probe the previous declaration before restoring it.
const platform = {
  supported_os: ['MacOS'],
  supported_accelerators: args.includes('--probe-metal') ? ['GPU :: Apple Metal'] : []
}
const manifest = read('node_list.json')
const ids = Object.keys(manifest).sort()
const objectInfo = read(schemaFile)
const title = 'mflux Runner · Offline test'
const endpoint = '/nodes/mflux-runner/versions/0.0.0/comfy-nodes'

function definition(id) {
  const info = objectInfo[id]
  assert.equal(info.display_name, manifest[id])
  return {
    comfy_node_name: id, category: info.category, description: info.description,
    input_types: JSON.stringify(info.input), return_types: JSON.stringify(info.output),
    return_names: JSON.stringify(info.output_name), output_is_list: info.output_is_list
  }
}

async function scenario(mode) {
  const first = mode === 'first-selection'
  const names = mode === 'names' ? ids : []
  const defs = (first || mode === 'definitions') ? ids.map(definition) : []
  const hit = {
    ...platform,
    objectID: 'mflux-runner', id: 'mflux-runner', name: title, publisher_id: 'local',
    description: 'Offline Manager test · ' + mode, latest_version: '0.0.0',
    latest_version_status: 'NodeVersionStatusActive', comfy_nodes: names,
    update_time: '2026-12-19T10:00:00Z', status: 'NodeStatusActive',
    repository_url: 'https://runner.invalid/mflux-runner', banner_url: 'https://runner.invalid/fixture/banner.png'
  }
  const other = {
    ...hit, objectID: 'example', id: 'example', name: 'Other offline pack',
    description: 'Open a different pack first', comfy_nodes: [], banner_url: null
  }
  const manager = {
    response(key) {
      if (key === '/1/indexes/*/queries') {
        return {results: [{hits: [other, hit], nbHits: 2, nbPages: 1, page: 0}, {hits: []}]}
      }
      if (key === '/nodes/mflux-runner' || key === '/nodes/example') {
        const pack = key.endsWith('example') ? other : hit
        return {id: pack.id, name: pack.name, ...platform,
          latest_version: {version: pack.latest_version, ...platform}}
      }
      if (key === '/nodes/example/versions/0.0.0/comfy-nodes') return {comfy_nodes: []}
      if (key === endpoint) return {comfy_nodes: defs}
    }
  }
  await withFrontend({staticDir, schemaFile, manager}, async page => {
    page.setDefaultTimeout(6000)
    const registered = await page.evaluate(() =>
      Object.keys(window.LiteGraph.registered_node_types).filter(id => id.startsWith('Runner')).sort())
    assert.deepEqual(registered, ids)
    await page.evaluate(() => window.comfyAPI.app.app.extensionManager.command.execute(
      'Comfy.Manager.CustomNodesManager.ShowCustomNodesMenu'
    ))
    const dialog = page.locator('.manager-dialog')
    const placeholder = dialog.getByText('No nodes found', {exact: true})
    const headers = dialog.getByTestId('node-header')
    // The empty-selection panel may cancel the first lookup on unmount.
    // Use a different pack first to exercise all three data states independently.
    if (!first) {
      await dialog.getByText(other.name, {exact: true}).first().click()
      await placeholder.waitFor()
    }
    const target = r => new URL(r.url()).pathname === endpoint
    let aborted = 0
    page.on('requestfailed', r => {
      if (target(r) && r.failure()?.errorText === 'net::ERR_ABORTED') aborted++
    })
    await Promise.all([
      first ? null : page.waitForResponse(target),
      dialog.getByText(title, {exact: true}).first().click()
    ])
    await dialog.getByText(title, {exact: true}).nth(1).waitFor()
    const issues = dialog.getByText(/GPU\/Accelerator not supported/)
    assert.deepEqual(await issues.allTextContents(), [], 'Unexpected Apple Silicon warning in ' + mode)
    const install = dialog.getByRole('button', {name: 'Install', exact: true})
    assert.ok(await install.count() >= 2)
    assert.equal(await install.locator('.text-warning').count(), 0)
    if (first) {
      await placeholder.or(headers.first()).first().waitFor()
      if (await placeholder.isVisible()) {
        if (!aborted) await page.waitForEvent('requestfailed', {predicate: target})
        assert(aborted > 0, 'First selection unexpectedly empty without a cancelled mock request')
        console.log('Manager offline first selection cancelled the simulated definitions lookup')
        return
      }
    }
    let focus
    if (mode === 'empty') {
      focus = placeholder
    } else if (mode === 'names') {
      focus = dialog.getByText(ids[0], {exact: true})
      for (const id of ids) await dialog.getByText(id, {exact: true}).waitFor()
    } else {
      focus = headers.first()
      await headers.last().waitFor()
      assert.deepEqual((await headers.allTextContents()).map(s => s.trim()).sort(), ids)
      const previews = dialog.getByTestId('node-preview')
      const missing = previews.filter({has: page.getByText('undefined', {exact: true})})
      assert.deepEqual(await missing.getByTestId('node-header').allTextContents(), [],
        'Explicit widget defaults are required in Manager previews')
      assert.match(await previews.filter({hasText: 'RunnerEditAdvanced'}).innerText(),
        /reference_resolution/)
    }
    await focus.waitFor()
    assert.equal(await headers.count(), defs.length)
    assert.equal(await placeholder.count(), mode === 'empty' ? 1 : 0)
    if (screenshots) {
      await focus.evaluate(el => {
        const sidebar = el.closest('.overflow-y-auto')
        sidebar.scrollTop += el.getBoundingClientRect().top - sidebar.getBoundingClientRect().top - 135
      })
      await page.evaluate(() => document.fonts.ready)
      await dialog.screenshot({path: path.join(screenshots, 'manager-' + mode + '.png')})
    }
    console.log('Manager offline', mode, 'registered', registered.length,
      'index names', names.length, 'previews', defs.length, 'placeholder', mode === 'empty')
  })
}

async function main() {
  for (const mode of ['first-selection', 'empty', 'names', 'definitions']) await scenario(mode)
}

main().catch(error => {console.error(error); process.exitCode = 1})
