"""Run one fixed, isolated mflux worker at a time per ComfyUI process."""

import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, UnidentifiedImageError

WORKER = Path(__file__).resolve().with_name("worker.py")
_slot = threading.Lock()
_SECONDARY = {
    "context": "out_full.png",
    "try_on": "out_full.png",
    "concept": "out_heatmap.png",
    "concept_image": "out_heatmap.png",
}


def _launch(directory, log):
    # Keep the venv executable path intact. Resolving a symlink can bypass the venv.
    python = sys.executable
    if not python or not os.path.isabs(python) or not WORKER.is_file():
        raise RuntimeError("Missing Python executable or Runner worker. Check the installation.")
    # Do not forward the host's tokens, Python search path or dynamic library overrides.
    env = {k: os.environ[k] for k in ("HOME", "LANG", "LC_CTYPE", "LC_ALL") if k in os.environ}
    env.update(
        PATH="/usr/bin:/bin:/usr/sbin:/sbin",
        TMPDIR=str(directory),
        HF_HUB_OFFLINE="1",
        HF_HUB_CACHE=str(directory / "hub"),
        HF_HOME=str(directory / "hf"),
        MFLUX_CACHE_DIR=str(directory / "mflux-cache"),
        MPLCONFIGDIR=str(directory / "matplotlib"),
        MPLBACKEND="Agg",
        TORCH_FORCE_WEIGHTS_ONLY_LOAD="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
        DO_NOT_TRACK="1",
        TOKENIZERS_PARALLELISM="false",
    )
    # Workflow data stays in job.json, never in this command or the environment.
    return subprocess.Popen(
        [python, "-I", "-B", str(WORKER)],
        shell=False,
        close_fds=True,
        start_new_session=True,
        cwd=directory,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        env=env,
    )


def stop(proc):
    """Reap our worker and signal any helpers still in its private process group."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                os.killpg(proc.pid, 0)  # Only helpers can still be alive.
            time.sleep(0.05)
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError as denied:
        # Darwin can report EPERM for a group whose leader exited just before
        # the signal. Only suppress it after reaping AND proving the group gone.
        if sys.platform != "darwin":
            raise
        try:
            proc.wait(timeout=0.1)
        except subprocess.TimeoutExpired:
            raise denied from None
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            return
        raise
    proc.wait()


def _step(path, steps):
    # tqdm writes carriage-return delimited updates to stderr. Never return the raw log.
    with path.open("rb") as stream:
        stream.seek(max(0, os.fstat(stream.fileno()).st_size - 2048))
        matches = re.findall(rb"\b(\d{1,3})/(\d{1,3}) \[", stream.read(2048))
    return max((int(n) for n, total in matches if 0 < int(n) <= int(total) == steps), default=0)


def _execute(root, steps, check, progress, task=None):
    with (root / "log").open("wb") as log:
        proc = _launch(root, log)
        try:
            progress(1)
            step = 0
            while proc.poll() is None:
                check()
                try:
                    proc.wait(0.1)
                except subprocess.TimeoutExpired:
                    if (done := _step(root / "log", steps)) > step:
                        step = done
                        progress(1 + step)
            check()
        finally:
            # Also covers a worker that exited while a helper was still alive.
            stop(proc)
    if proc.returncode == 72:
        raise RuntimeError("Cannot import MLX or mflux. Check requirements-macos.txt in ComfyUI's Python.")
    if proc.returncode or not (root / "out.png").is_file():
        raise RuntimeError(
            f"mflux failed (exit {proc.returncode}). Check the local export, LoRA compatibility and dependencies."
        )
    try:
        outputs = []
        for name in ("out.png", _SECONDARY.get(task)):
            if name is None:
                continue
            path = root / name
            if path.is_symlink() or not path.is_file():
                raise RuntimeError(f"mflux did not return the expected {name}.")
            with Image.open(path) as result:
                outputs.append(result.copy())  # Detach before removing the job directory.
            check()
    except (OSError, UnidentifiedImageError) as exc:
        raise RuntimeError("mflux returned an unreadable PNG.") from exc
    check()
    progress(steps + 2)
    return outputs[0] if len(outputs) == 1 else tuple(outputs)


def run(job, check, progress, images=()):
    while not _slot.acquire(timeout=0.1):
        check()
    try:
        check()
        with TemporaryDirectory(prefix="mflux-runner-") as tmp:
            root = Path(tmp).resolve(strict=True)
            paths = []
            for i, image in enumerate(images):
                path = root / f"input-{i}.png"
                image.save(path)
                paths.append(str(path))
            check()
            (root / "job.json").write_text(json.dumps(dict(job, images=paths)), encoding="utf-8")
            return _execute(root, job["steps"], check, progress, job.get("task"))
    finally:
        _slot.release()
