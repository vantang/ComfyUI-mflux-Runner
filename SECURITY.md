# Process and data boundaries

Runner is a local ComfyUI extension. Treat the host, installed Python packages, registered model directories and files inside them as trusted. This design is intended for a single-user Mac. A separate process is useful for memory ownership and cancellation. It does not sandbox code from the current user account.

## Why the worker uses Popen

[runner.py](runner.py) starts one bundled [worker.py](worker.py) with a fixed argument vector consisting of the current Python interpreter, `-I`, `-B` and the absolute worker path. Only the worker process loads MLX and calls a family’s deferred mflux import. The host polls progress, handles interruption and reaps the child even when inference fails.

- Shell interpretation is disabled. The worker receives a private session, closed extra file descriptors and no standard input. A workflow cannot supply an executable, script, command string or extra flags.
- The environment permits the home directory and selected locale settings. The system search path, temporary directory and offline flags are set explicitly. The launcher does not copy tokens, proxy settings, arbitrary Python paths or dynamic library overrides from the host environment. The worker still runs under the same OS account and can access files available to it.
- Prompts, configuration and input images travel through a private temporary directory. The worker constructs arguments for mflux's Python CLI parser in memory. User text is bound to a single named option, such as `--prompt=` or `--instruction=`, including text that begins with a dash. No second command is launched by Runner.
- Runner has no install hook or runtime package installation. In particular it never invokes pip, uv, a shell or a download utility during node execution. Dependency changes require a separate, explicit user action. See the [Comfy Registry standards](https://docs.comfy.org/registry/standards) and [Python subprocess documentation](https://docs.python.org/3/library/subprocess.html).

## Files and offline behavior

[Model discovery](engine/catalog.py) accepts names from the local catalogs. The host resolves each configured `mlx` and `loras` root, including extra model paths, ComfyUI's model directory and the legacy shared directory. A root may itself be a link to a trusted shared location. An entry and its contents must stay within the same resolved root. Register additional roots directly in ComfyUI. Keep a complete model export together under one root.

- [Task nodes](comfy_nodes/execution.py) accept explicit inputs. A separate list of allowed options for each task protects the loader's model, family, precision and ordered adapters. Only the host binds the catalog roots, input paths and source dimensions.
- During discovery, Runner checks the destination before reading a manifest or precision index. On selection it also checks the export tree, including optional files, nested directories, tokenizers and shards. Broken links, cycles, special files and links leaving the root are rejected. Companion checkpoints must stay under the selected model's `mlx` root.
- The host rechecks the catalog selection before dispatch. The worker checks model identity, bit depth, adapters and companions again before importing mflux. It accepts only the numbered input images in its private directory. [Runner's file reader](engine/paths.py) opens resolved metadata, Z-Image adapter headers and the private job file without following substituted links. On macOS it uses [O_NOFOLLOW_ANY](https://docs.python.org/3/library/os.html#os.O_NOFOLLOW_ANY). On other supported POSIX test hosts it opens each component relative to the preceding directory.

These checks cover location and structure. They do not authenticate weights, ensure adapter compatibility or protect against a process with permission to rewrite files while native libraries are loading them. Keep model directories writable only by trusted users and avoid changing an export during inference.

The worker loads [the bundled engine](engine/__init__.py) from a fixed location relative to its own file. It does not add the job directory, model folders or the plugin root to `sys.path`. The host and worker each check requests against [the registered families](engine/families/__init__.py). Workflow data cannot register a family or specify a module to import.

Only use trusted weights and companion files. Depth Pro, HED and pose use local Torch checkpoints. The worker sets `TORCH_FORCE_WEIGHTS_ONLY_LOAD=1` even for upstream calls that request unrestricted loading. Never loosen this setting for an unverified file. A checkpoint that needs unsupported objects can fail to load. Other controls can use existing mflux exports or the dedicated local Krea control file. See [companion paths](docs/WORKFLOWS.md#companion-files).

The worker creates private paths for the Hub, mflux and Matplotlib caches. Local aliases for Lens and the depth and annotation checkpoints live inside the job directory. Runner removes those links with the job and leaves the source files in place. It enables Hugging Face and Transformers offline mode, disables implicit Hub authentication and telemetry, and blocks Python urllib requests, address resolution and IPv4/IPv6 socket connect events. This is defense in depth. It does not enforce a system firewall, restrict unrelated plugins or prevent all native library I/O. ComfyUI's own history, metadata, input and output policies still apply.

The worker returns temporary PNGs with fixed names. Two-panel tasks also return the full canvas. Concept tasks include a heatmap. The host rejects missing files and symlinked outputs. Basic nodes return RGB tensors. Advanced nodes with a mask output preserve inverse alpha separately. Some native commands also write temporary sidecars such as structured FIBO captions. Progress is parsed from the last 2 KiB of a private log. Node errors summarize failure without quoting the log or the prompt. The temporary directory is removed on ordinary completion, error and cancellation. A host crash, forced termination or power loss can leave files or a child behind. Check for an active job before removing stale `mflux-runner-*` directories.

## Interrupts and reports

The backend serializes workers within one instance. Queued callers check interruption while waiting. During execution the host polls at about 100 ms intervals, sends SIGTERM to the private process group on cleanup, escalates to SIGKILL if the group remains after two seconds and waits for its direct child. Independent ComfyUI instances are not coordinated.

Report security concerns privately to the maintainer through the repository's private vulnerability reporting channel when available. Include affected versions and a minimal reproduction with dummy inputs. Omit personal prompts, images, private paths, access tokens and raw logs from public reports.
