// Round-trip the actual repository examples in the installed frontend.
const assert = require('node:assert/strict')
const path = require('node:path')
const { withFrontend, files, read } = require('./browser.cjs')

const [staticDir, schemaFile, preview, screenshot] = process.argv.slice(2)
assert(staticDir && schemaFile, 'Expected a ComfyUI static directory and a schema JSON file')
assert.equal(Boolean(preview), Boolean(screenshot), 'Supply both preview and screenshot paths')
const flows = files('example_workflows')
const apps = files('extras/apps')
const advanced = files('extras/advanced')
const templates = read('extras/Runner-templates.json').templates

async function checkFormHints(page, file) {
  const canvas = read(file)
  const inputs = canvas.extra.linearData.inputs
  const hints = inputs.map(row => row[2].description.trim()).filter(Boolean)
  // Exercise the same form when a canvas is opened in App Mode.
  canvas.extra.linearMode = true
  await page.evaluate(async ({canvas, name}) => {
    const app = window.comfyAPI.app.app
    await app.loadGraphData(canvas, true, true, name)
    await document.fonts.ready
    await new Promise(resolve => requestAnimationFrame(resolve))
  }, {canvas, name: path.basename(file)})

  const panel = page.getByTestId('linear-widgets')
  await panel.waitFor({state: 'visible'})
  assert.equal(await panel.getByTestId('app-mode-widget-item').count(), inputs.length, file)
  const labels = await panel.getByTestId('app-mode-widget-description').evaluateAll(rows =>
    rows.filter(row => row.innerText.trim()).map(row => {
      const el = row.querySelector('.editable-text') || row
      // scrollWidth rounds to integer pixels and misses a clipped final digit.
      const range = document.createRange()
      range.selectNodeContents(el)
      const width = el.getBoundingClientRect().width
      const clipped = width === 0 || range.getBoundingClientRect().width > width || el.scrollWidth > el.clientWidth
      return {text: el.innerText.trim(), clipped}
    }))
  assert.deepEqual(labels.map(l => l.text), hints, file)
  return labels.filter(l => l.clipped).map(l => file + ' — ' + l.text)
}

withFrontend({staticDir, schemaFile, preview}, async page => {
  // Manager renders the declared defaults. Compare them with new canvas
  // instances, before loading a workflow that already has saved values.
  const schema = read(schemaFile)
  const ids = Object.keys(read('node_list.json'))
  const defaults = await page.evaluate(ids => {
    const graph = window.comfyAPI.app.app.graph
    return Object.fromEntries(ids.map(id => {
      const node = window.LiteGraph.createNode(id)
      graph.add(node)
      const widgets = (node.widgets || []).filter(w => w.name !== 'control_after_generate')
      const values = Object.fromEntries(widgets.map(w => [w.name, w.value]))
      graph.remove(node)
      return [id, values]
    }))
  }, ids)
  for (const id of ids) {
    const input = schema[id].input
    const specs = {...input.required, ...input.optional}
    for (const [key, value] of Object.entries(defaults[id])) {
      const [type, options] = specs[key]
      assert(Object.hasOwn(options, 'default'), id + '.' + key)
      assert.deepEqual(value, options.default, id + '.' + key)
      if (type === 'COMBO') assert(options.options.includes(value), id + '.' + key)
    }
  }
  console.log('Canvas defaults match Manager metadata', ids.length)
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
  let advancedLinks = 0
  for (const file of advanced) {
    const canvas = read(file)
    const name = path.basename(file)
    const expected = {}
    for (const node of canvas.nodes) {
      const inputs = {}
      for (const socket of node.inputs) {
        if (socket.link != null) {
          const [, parent, slot] = canvas.links.find(link => link[0] === socket.link)
          inputs[socket.name] = [String(parent), slot]
        } else if (socket.widget) {
          inputs[socket.name] = node.widgets_values_named[socket.name]
        }
      }
      expected[node.id] = {class_type: node.type, inputs}
    }
    const stages = await page.evaluate(async ({canvas, name}) => {
      const app = window.comfyAPI.app.app
      const results = []
      for (const prefix of ['open-', 'reload-']) {
        await app.loadGraphData(canvas, true, true, prefix + name)
        const output = (await app.graphToPrompt()).output
        for (const item of Object.values(output)) delete item._meta
        const nodes = app.graph._nodes
        const overlap = []
        for (const a of nodes) for (const b of nodes) {
          if (a.id < b.id && a.pos[0] < b.pos[0] + b.size[0] && b.pos[0] < a.pos[0] + a.size[0]
              && a.pos[1] < b.pos[1] + b.size[1] + 30 && b.pos[1] < a.pos[1] + a.size[1] + 30)
            overlap.push([a.id, b.id])
        }
        const controls = nodes.flatMap(n => (n.widgets || [])
          .filter(w => w.name === 'control_after_generate').map(w => w.value))
        canvas = structuredClone(app.graph.serialize())
        results.push({output, controls, overlap, links: canvas.links.length,
          missing: nodes.filter(n => n.has_errors).map(n => n.type)})
      }
      return results
    }, {canvas, name})
    for (const stage of stages) {
      assert.deepEqual(stage.missing, [], name)
      assert.deepEqual(stage.overlap, [], name)
      assert.equal(stage.links, canvas.links.length, name)
      assert(stage.controls.every(c => c === 'fixed'), name)
      assert.deepEqual(stage.output, expected, name)
    }
    advancedLinks += canvas.links.length
  }
  console.log('Advanced workflows loaded and reopened', advanced.length, 'links', advancedLinks)
  // App Mode remembers the panel width from the first form opened.
  const viewport = page.viewportSize()
  await page.setViewportSize({width: 1280, height: 800})
  const clipped = []
  for (const file of [...apps, ...flows]) clipped.push(...await checkFormHints(page, file))
  assert.deepEqual(clipped, [], 'Truncated App Mode descriptions')
  console.log('App Mode descriptions fit', apps.length + flows.length, 'forms')
  await page.setViewportSize(viewport)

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
}).then(() => console.log('All offline UI checks passed'))
  .catch(error => {console.error(error); process.exitCode = 1})
