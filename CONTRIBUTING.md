# Contributing

[Architecture and model integration (简体中文)](docs/ARCHITECTURE.md) · [Node extraction (简体中文)](docs/REGISTRY.md) · [Local development roadmap (简体中文)](docs/ROADMAP.md)

Start with a small change and its regression test. Preserve the existing node IDs, port names and example graphs when there is a compatible way to do so. Keep generation and all MLX imports inside the worker. Avoid runtime installers, model downloads and user-selectable commands.

## Portable checks

Use Python 3.11 or newer in a test environment. From the repository root run the following commands.

```sh
python -m pip install -r tests/requirements.txt
python -B -m unittest discover -s tests -v
python -B -m scripts.model_matrix --check
```

Regenerate [the matrix](docs/MODELS.md) after changing a family or task with `python -B -m scripts.model_matrix`. Tests use tiny color fixtures and local workers. Optional native checks run the mflux CLI with mocked constructors and read scalar safetensor fixtures. They are skipped when mflux is absent. No model weights are needed. The publish guard tests are local and cannot publish a package.

## Isolated ComfyUI checks

Use a Python environment that can run your local ComfyUI checkout. Set `COMFY_CORE` to its directory containing `nodes.py`. The commands use the CPU executor, generated fixtures and an in-memory route handler. No ComfyUI server is started.

```sh
mkdir -p output/playwright
python -B tests/isolated.py "$COMFY_CORE" --schema-out output/playwright/nodes.json \
  --inventory-out output/playwright/runner-inventory.json
python -B scripts/advanced_examples.py output/playwright/nodes.json --check
python -B tests/isolated.py "$COMFY_CORE" --package "$EXTRACTED_NODE_DIR"
```

The inventory lists only Runner IDs, labels, categories and socket types. Keep the full schema local. Omit `--check` to regenerate the advanced canvases after intentional schema changes. The last command is for a separately extracted node package. The default tests do not load weights. The historical `--real` and `--demo` modes opt into actual inference and require local assets. Keep both out of CI.

For the optional frontend test, use Node.js, Playwright with a locally available Chromium and the installed ComfyUI frontend bundle. The test intercepts requests in an offline browser context and never queues a prompt. It inserts the personal templates and checks the API data exported by each workflow and app against the corresponding JSON. It also opens the basic workflows and apps in App Mode at 1280 × 800 and checks that each field description fits the panel. The reference run used frontend 1.61.21.

```sh
STATIC="$(python -c 'import pathlib, comfyui_frontend_package as f; print(pathlib.Path(f.__file__).parent / "static")')"
node tests/frontend.cjs "$STATIC" output/playwright/nodes.json
node tests/manager.cjs "$STATIC" output/playwright/nodes.json
```

The Manager test uses a synthetic pack and local fixtures for the index and version responses. It checks the install buttons and GPU warnings with a simulated Apple Silicon device. It also checks registration independently of the panel and probes the first-selection cancellation seen on frontend 1.61.21. Append an output directory to `manager.cjs` for offline screenshots.

To evaluate restoring the Apple Metal classifier, append `--probe-metal` to the Manager command. This optional probe reproduces the false conflict on frontend 1.61.21 and is expected to fail there. See the [restoration checks](docs/REGISTRY.md) before changing the classifier.

Set `BROWSER_CHANNEL=chrome` to use a local Chrome installation. To capture the last workflow with `frontend.cjs`, append a previously generated comparison PNG and a destination screenshot path. Only supply images you are authorized to share. The resulting preview must identify the image source.

## Changes and releases

- Include the OS, chip, memory, Python, ComfyUI, frontend, mflux and MLX versions when reporting compatibility issues. Include the smallest sanitized workflow that reproduces the issue.
- Keep credentials, home paths, raw logs, weights and test outputs out of Git. Remove identifying image metadata. Follow the [security notes](SECURITY.md).
- Stage the intended files, then run `python -B scripts/check_release.py`. The command checks the tracked source, publication rules and every ZIP member in memory. Only a clean local commit can write packaged deliverables.
- Keep performance claims tied to the measured revision, settings and timing boundary. Report stopped runs. Label browser, mock and inference checks separately.

Before cutting a new tag, follow the [release checklist](docs/RELEASE.md). The manual [GitHub workflow](.github/workflows/release.yml) defaults to a preview. The [Registry workflow](.github/workflows/publish.yml) requires a separate dispatch and protected environment approval.

## Migrate a legacy Klein export

`scripts/migrate_klein.py` handles the single-loader FLUX.2 Klein 4B Q8 canvases, linear apps and template lists used in the original workflow set. It reads a JSON export and creates a new JSON file. It does not install anything, touch the input or disable nodes.

```sh
python -B scripts/migrate_klein.py original.json converted.json \
  --mlx "$MODEL_ROOT/mlx" --loras "$MODEL_ROOT/loras" --inputs "$COMFY_INPUT"
```

The source must point to an existing 4B Q8 export. Use guidance 1, default attention and one or two newline-separated paths for Edit. The converter maps image paths to local Load Image nodes, moves LoRA values to separate selectors and adds Save Image for the former automatic output, including intermediate drafts. Existing final composites and previews stay connected. Applications retain the selected outputs. A connected widget, subgraph or option outside this subset may need manual migration. Check every Note for obsolete instructions and keep the original JSON outside the live profile.

Before disabling either old package, verify the input files, registered model keys, app fields, masks, seeds, save destinations and both reference slots with the new nodes. Preserve shared dependencies and back up the existing node directories and profile together. To roll back, restore that matching set and restart ComfyUI.
