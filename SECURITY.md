# Process and data boundaries

Runner is a local ComfyUI extension. Treat the host, installed Python packages, registered model directories and files inside them as trusted. This design is intended for a single-user Mac. A separate process is useful for memory ownership and cancellation. It does not sandbox code from the current user account.

## Why the worker uses Popen

[runner.py](runner.py) starts one bundled [worker.py](worker.py) with a fixed argument vector consisting of the current Python interpreter, `-I`, `-B` and the absolute worker path. The worker is the only production module that imports MLX or mflux. The host can poll progress, react to ComfyUI interruption and reap the child even when inference fails. Removing that boundary would put the MLX model in the host. A blocking call would complicate cancellation and progress reporting.

- Shell interpretation is disabled. The worker receives a private session, closed extra file descriptors and no standard input. A workflow cannot supply an executable, script, command string or extra flags.
- The environment permits the home directory and selected locale settings. The system search path, temporary directory and offline flags are set explicitly. The launcher does not copy tokens, proxy settings, arbitrary Python paths or dynamic library overrides from the host environment. The worker still runs under the same OS account and can access files available to it.
- Prompts, configuration and input images travel through a private temporary directory. The worker constructs arguments for mflux's Python CLI parser in memory. A prompt is attached to a single `--prompt=` option, including prompts that begin with a dash. No second command is launched by Runner.
- Runner has no install hook or runtime package installation. In particular it never invokes pip, uv, a shell or a download utility during node execution. Dependency changes require a separate, explicit user action. See the [Comfy Registry standards](https://docs.comfy.org/registry/standards) and [Python subprocess documentation](https://docs.python.org/3/library/subprocess.html).

## Files and offline behavior

[Model discovery](catalog.py) accepts only names in configured local catalogs. It checks the Q8 manifest, tokenizer and referenced shards before dispatch. The checks cover structure and presence. They cannot establish file integrity or adapter compatibility. A symlink placed by the model directory owner can point elsewhere.

The worker enables Hugging Face and Transformers offline mode, disables implicit Hub authentication and telemetry, and blocks Python IPv4/IPv6 socket connect events. This is defense in depth. It does not enforce a system firewall, restrict unrelated plugins or prevent all native library I/O. ComfyUI's own history, metadata, input and output policies still apply.

Only the final RGB tensor leaves the worker through a temporary PNG. Progress is parsed from the last 2 KiB of a private log. Node errors summarize failure without quoting the log or the prompt. The temporary directory is removed on ordinary completion, error and cancellation. A host crash, forced termination or power loss can leave files or a child behind. Check for an active job before removing stale `mflux-runner-*` directories.

## Interrupts and reports

The backend serializes workers within one instance. Queued callers check interruption while waiting. During execution the host polls at about 100 ms intervals, sends SIGTERM to the private process group on cleanup, escalates to SIGKILL if the group remains after two seconds and waits for its direct child. Independent ComfyUI instances are not coordinated.

Report security concerns privately to the maintainer through the repository's private vulnerability reporting channel when available. Include affected versions and a minimal reproduction with dummy inputs. Omit personal prompts, images, private paths, access tokens and raw logs from public reports.
