"""ComfyUI V3 extension. The inference worker does not import this package."""

from comfy_api.latest import ComfyExtension

from .comfy_nodes.composition import InContext, TryOn
from .comfy_nodes.concept import Concept
from .comfy_nodes.control import Control, ControlUpscale, DepthControl, DepthPro
from .comfy_nodes.edit import Fill, Redux, Reference, ReferenceEdit
from .comfy_nodes.generation import Advanced, Edit, Generate
from .comfy_nodes.loaders import Adapter, Local, LocalModel
from .comfy_nodes.union import ControlImage, Union
from .comfy_nodes.upscale import Upscale


class Extension(ComfyExtension):
    async def get_node_list(self):
        return [
            Local, LocalModel, Adapter, Generate, Edit, Advanced, Upscale,
            Reference, ReferenceEdit, Fill, Redux, InContext, TryOn,
            Control, ControlUpscale, DepthControl, DepthPro, ControlImage, Union, Concept,
        ]


async def comfy_entrypoint():
    return Extension()
