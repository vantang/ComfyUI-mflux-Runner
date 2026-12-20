"""FLUX.1 uses CLIP and T5. Its specialized checkpoints have distinct task sets."""

from dataclasses import replace

from ..exports import IndexedExport
from ..registry import Model
from ..tasks.concept import Analyze, Concept
from ..tasks.edit import Fill
from ..tasks.generation import Generate
from ..tasks.references import InContext, Kontext, Redux, TryOn


def _concept():
    from mflux.models.flux.cli import flux_concept

    return flux_concept


def _analyze():
    from mflux.models.flux.cli import flux_concept_from_image

    return flux_concept_from_image


CONCEPTS = (Concept("mflux-concept", _concept), Analyze("mflux-concept-from-image", _analyze))


def _generate():
    from mflux.models.flux.cli import flux_generate

    return flux_generate


def _kontext():
    from mflux.models.flux.cli import flux_generate_kontext

    return flux_generate_kontext


def _fill():
    from mflux.models.flux.cli import flux_generate_fill

    return flux_generate_fill


def _redux():
    from mflux.models.flux.cli import flux_generate_redux

    return flux_generate_redux


def _context():
    from mflux.models.flux.cli import flux_generate_in_context_dev

    return flux_generate_in_context_dev


def _context_edit():
    from mflux.models.flux.cli import flux_generate_in_context_edit

    return flux_generate_in_context_edit


def _try_on():
    from mflux.models.flux.cli import flux_generate_in_context_catvton

    return flux_generate_in_context_catvton


LAYOUT = IndexedExport(
    components=("transformer", "vae", "text_encoder", "text_encoder_2"),
    required_files=(),
    alternatives=(("tokenizer/tokenizer.json", "tokenizer/vocab.json"),
                  ("tokenizer_2/spiece.model", "tokenizer_2/tokenizer.json")),
)
REDUX = replace(LAYOUT, components=(*LAYOUT.components, "image_encoder", "image_embedder"))
DEV = Generate("mflux-generate", _generate, guidance=None)
FAST = Generate("mflux-generate", _generate, allow_guidance=False)
CONTEXT = InContext("mflux-generate-in-context", _context)
EDIT = InContext("mflux-generate-in-context-edit", _context_edit, edit=True)
MODELS = (
    Model("dev", "FLUX.1 Dev", "^flux-?1-dev$", 25, (DEV, CONTEXT, *CONCEPTS), LAYOUT),
    Model("schnell", "FLUX.1 Schnell", "^flux-?1-schnell$", 4, (FAST, *CONCEPTS), LAYOUT),
    Model("krea-dev", "FLUX.1 Krea Dev", "^flux-?1-krea-dev$", 25, (DEV, *CONCEPTS), LAYOUT),
    Model("dev-kontext", "Kontext", "^flux-?1-kontext-dev$", 25,
          (Kontext("mflux-generate-kontext", _kontext),), LAYOUT),
    Model("dev-fill", "Fill", "^flux-?1-fill-dev$", 25,
          (Fill("mflux-generate-fill", _fill), EDIT), LAYOUT),
    Model("dev-redux", "Redux", "^flux-?1-redux-dev$", 25,
          (Redux("mflux-generate-redux", _redux),), REDUX),
    Model("dev-fill-catvton", "CatVTON", "^flux-?1-fill-dev-catvton$", 25,
          (TryOn("mflux-generate-in-context-catvton", _try_on),), LAYOUT),
)
