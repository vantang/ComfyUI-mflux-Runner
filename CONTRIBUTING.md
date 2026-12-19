# Contributing

Start with a small change and its regression test. Preserve the existing node IDs, port names and example graphs when there is a compatible way to do so. Keep generation and all MLX imports inside the worker. Avoid runtime installers, model downloads and user-selectable commands.

## Portable checks

Use Python 3.11 or newer in a test environment. From the repository root run the following commands.

```sh
python -m pip install -r tests/requirements.txt
python -B -m unittest discover -s tests -v
```

Tests use tiny color fixtures and local workers. The native parser case is skipped when mflux is absent. It parses options only. The publish guard tests are local and cannot publish a package.

## Isolated ComfyUI checks

Use a Python environment that can run your local ComfyUI checkout. Set `COMFY_CORE` to its directory containing `nodes.py`. The commands use the CPU executor, generated fixtures and an in-memory route handler. No ComfyUI server is started.

```sh
mkdir -p output/playwright
python -B tests/isolated.py "$COMFY_CORE" --schema-out output/playwright/nodes.json
python -B tests/isolated.py "$COMFY_CORE" --package "$EXTRACTED_NODE_DIR"
```

The second command is for a separately extracted node package. The default tests do not load weights. The historical `--real` and `--demo` modes opt into actual inference and require local assets. Keep both out of CI.

For the optional frontend test, use Node.js, Playwright with a locally available Chromium and the installed ComfyUI frontend bundle. The test intercepts requests in an offline browser context and never queues a prompt. It inserts the personal templates and checks the API data exported by each workflow and app against the corresponding JSON. The reference run used frontend 1.61.21.

```sh
STATIC="$(python -c 'import pathlib, comfyui_frontend_package as f; print(pathlib.Path(f.__file__).parent / "static")')"
node tests/frontend.cjs "$STATIC" output/playwright/nodes.json
```

Set `BROWSER_CHANNEL=chrome` to use a local Chrome installation. To capture the last workflow, append a previously generated comparison PNG and a destination screenshot path. Only supply images you are authorized to share. The resulting preview must identify the image source.

## Changes and releases

- Include the OS, chip, memory, Python, ComfyUI, frontend, mflux and MLX versions when reporting compatibility issues. Include the smallest sanitized workflow that reproduces the issue.
- Keep credentials, home paths, raw logs, weights and test outputs out of Git. Remove identifying image metadata. Follow the [security notes](SECURITY.md).
- Stage the intended files, then run `python -B scripts/check_release.py`. The command checks the tracked source, publication rules and every ZIP member in memory. Only a clean local commit can write packaged deliverables.
- Keep performance claims tied to the measured revision, settings and timing boundary. Report stopped runs. Label browser, mock and inference checks separately.

See the [release checklist](docs/RELEASE.md) for the independent GitHub, Registry, extraction and Manager checks.
