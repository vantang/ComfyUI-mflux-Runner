"""Header-only adapter checks. Never import a model or deserialize tensor data here."""

import json
from pathlib import Path

from .paths import open_regular


def check_dynamic_lora(base, path):
    if not base.startswith("z-image"):
        return
    try:
        with open_regular(Path(path)) as stream:
            n = int.from_bytes(stream.read(8), "little")
            if not 2 <= n <= 16 * 1024 * 1024:
                raise ValueError("Header size")
            content = stream.read(n)
            if len(content) != n:
                raise ValueError("Truncated header")
            header = json.loads(content)
            if not isinstance(header, dict) or not header:
                raise ValueError("Missing tensor metadata")
    except (OSError, ValueError, RecursionError) as exc:
        raise ValueError("Cannot read the Z-Image LoRA safetensors header.") from exc
    if any(k.endswith((".diff", ".diff_b")) for k in header):
        raise ValueError("This Z-Image LoRA contains .diff or .diff_b patches. Use a dynamic LoRA without direct deltas.")
