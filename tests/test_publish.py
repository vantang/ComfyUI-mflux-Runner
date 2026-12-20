import json
import tomllib
import unittest

from scripts.check_publish import verify
from scripts.check_release import LEGACY, ROOT, artifact_stem, check_nodes

PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]


class ReleaseGuard(unittest.TestCase):
    def test_manager_platform_metadata(self):
        # Manager 1.61.21 compares the raw GPU classifier with "CPU" or "Metal".
        # Recheck the restoration criteria in docs/REGISTRY.md before changing this.
        platforms = [c for c in PROJECT["classifiers"]
                     if c.startswith(("Operating System ::", "Environment ::"))]
        self.assertEqual(platforms, ["Operating System :: MacOS"])
        self.assertIn("Apple Silicon", PROJECT["description"][:48])

    def test_manager_index_matches_static_v3_declarations(self):
        def declaration(key):
            return (f"class Node(io.ComfyNode):\n    def define_schema(cls): "
                    f"return io.Schema(node_id={key}, display_name={key})\n")

        source = "".join(declaration(repr(k)) for k in LEGACY)
        manifest = {"node_list.json": json.dumps({k: k for k in LEGACY})}
        self.assertEqual(check_nodes({**manifest, "nodes.py": source}), LEGACY)
        for changed in (source.replace("io.ComfyNode", "Parent", 1),
                        source.replace("display_name=", "unknown=", 1),
                        source + declaration("cls.id"), source + declaration("'Ghost'"),
                        source + declaration("'RunnerEdit'")):
            with self.subTest(source=changed), self.assertRaises(ValueError):
                check_nodes({**manifest, "nodes.py": changed})
        for legacy in ("NODE_CLASS_MAPPINGS = {}", "from .old import NODE_CLASS_MAPPINGS"):
            with self.assertRaisesRegex(ValueError, "Legacy"):
                check_nodes({**manifest, "nodes.py": source, "__init__.py": legacy})
        with self.assertRaisesRegex(ValueError, "Duplicate Manager"):
            check_nodes({"node_list.json": '{"dup":"first","dup":"second"}'})

    def test_v3_list_rejects_unregistered_or_wrongly_imported_classes(self):
        names = ", ".join(sorted(LEGACY))
        body = (f"from .nodes import {names}\nclass Extension(ComfyExtension):\n"
                f"    async def get_node_list(self): return [{names}]\n"
                "async def comfy_entrypoint(): return Extension()\n")
        package = {
            "node_list.json": json.dumps({k: k for k in LEGACY}),
            "nodes.py": "".join(f"class {k}(io.ComfyNode):\n    def define_schema(cls): "
                                f"return io.Schema(node_id={k!r}, display_name={k!r})\n" for k in LEGACY),
        }
        self.assertEqual(check_nodes({**package, "__init__.py": body}), LEGACY)
        for changed in (body.replace(f"[{names}]", "[]"),
                        body.replace(f"[{names}]", f"[{names}, RunnerEdit]"),
                        body.replace("from .nodes", "from .other"),
                        body.replace("return Extension()", "return Removed()")):
            with self.subTest(source=changed), self.assertRaises(ValueError):
                check_nodes({**package, "__init__.py": changed})

    def test_release_and_candidate_names(self):
        version = PROJECT["version"]
        self.assertEqual(artifact_stem(version), f"ComfyUI-mflux-Runner-v{version}")
        self.assertEqual(artifact_stem(version, 1), f"ComfyUI-mflux-Runner-v{version}-rc.1")
        for rc in (0, -1):
            with self.subTest(rc=rc), self.assertRaises(ValueError):
                artifact_stem(version, rc)

    def test_exact_approved_tag_only(self):
        head = "a" * 40
        project = PROJECT
        env = dict(
            GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_REPOSITORY="vantang/ComfyUI-mflux-Runner",
            CONFIRMATION="publish-mflux-runner",
            GITHUB_REF=f"refs/tags/v{project['version']}",
            GITHUB_SHA=head,
            APPROVED_SHA=head,
        )
        verify(env, head, project)
        for key, value in (
            ("GITHUB_EVENT_NAME", "push"),
            ("GITHUB_REPOSITORY", "other/repo"),
            ("GITHUB_REF", "refs/heads/main"),
            ("GITHUB_REF", "refs/tags/v0.1.0"),
            ("GITHUB_REF", env["GITHUB_REF"] + "-rc.1"),
            ("CONFIRMATION", ""),
            ("GITHUB_SHA", "b" * 40),
            ("APPROVED_SHA", head[:7]),
            ("APPROVED_SHA", "b" * 40),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                verify(dict(env, **{key: value}), head, project)
        with self.assertRaises(ValueError):
            verify(dict(env, GITHUB_SHA="abc", APPROVED_SHA="abc"), "abc", project)
