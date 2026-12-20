"""Exercise the installer handoff and GitHub release guard without network access."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts import check_publish, github_release
from scripts.check_release import ROOT, check_ci


REPO = "vantang/ComfyUI-mflux-Runner"
SHA = "a" * 40
TAG = "v1.2.3"
ZIP = "ComfyUI-mflux-Runner-v1.2.3.zip"
PROJECT = {"name": "mflux-runner", "version": "1.2.3"}
ENV = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REPOSITORY=REPO,
           GITHUB_REF="refs/tags/v1.2.3", GITHUB_SHA=SHA, APPROVED_SHA=SHA,
           CONFIRMATION="release-mflux-runner")


class GitHubRelease(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.payload = b"installer from the verified build"
        self.digest = hashlib.sha256(self.payload).hexdigest()
        self.line = f"{self.digest}  {ZIP}\n"
        (self.folder / ZIP).write_bytes(self.payload)
        (self.folder / "COMMIT").write_text(SHA + "\n")
        (self.folder / "SHA256SUMS").write_text(self.line + "b" * 64 + "  source.zip\n")
        (self.folder / "source.zip").write_bytes(b"private preview")
        self.log = "# History\n\n## 1.2.3\n\n- [Edit](docs/MODELS.md)\n\n## 1.2.2\n\n- Old\n"

    def stage(self):
        return github_release.stage(self.folder, TAG, SHA, self.log)

    def test_prepare_only_the_verified_installer_and_one_checksum(self):
        out = self.stage()
        self.assertEqual({p.name for p in out.iterdir()}, {ZIP, "SHA256SUMS", "release.md"})
        self.assertEqual((out / ZIP).read_bytes(), self.payload)
        self.assertEqual((out / "SHA256SUMS").read_text(), self.line)
        notes = (out / "release.md").read_text()
        self.assertIn("https://github.com/vantang/ComfyUI-mflux-Runner/blob/v1.2.3/docs/MODELS.md", notes)
        self.assertIn(self.digest, notes)
        self.assertNotIn("Old", notes)

    def test_main_preview_keeps_the_installer_and_uses_commit_links(self):
        out = github_release.stage(self.folder, TAG, SHA, self.log, main_preview=True)
        self.assertEqual((out / ZIP).read_bytes(), self.payload)
        self.assertEqual((out / "SHA256SUMS").read_text(), self.line)
        notes = (out / "release.md").read_text()
        self.assertIn("Preview", notes)
        self.assertIn(f"/blob/{SHA}/docs/MODELS.md", notes)
        self.assertIn(f"/blob/{SHA}/README.md", notes)
        self.assertNotIn(f"/blob/{TAG}/", notes)

    def test_wrong_commit_or_modified_build_cannot_be_staged(self):
        for name in ("COMMIT", ZIP, "SHA256SUMS"):
            with self.subTest(name=name):
                file = self.folder / name
                original = file.read_bytes()
                file.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    self.stage()
                file.write_bytes(original)

    def test_stale_or_ambiguous_release_notes_block_the_release(self):
        for log in ("## 1.2.2\nOld\n", self.log + "## 1.2.3\nDuplicate\n", "## 1.2.3\n\n## 1.2.2\nOld",
                    "## 1.2.4\nNew\n" + self.log):
            with self.subTest(log=log), self.assertRaises(ValueError):
                github_release.stage(self.folder, TAG, SHA, log)

    def publish(self, folder, responses=(), **changes):
        env = dict(ENV, GITHUB_ACTIONS="true", GH_TOKEN="fixture", EXPECTED_DIGEST=self.digest)
        env.update(changes)
        with (patch.dict(os.environ, env, clear=True), patch.object(subprocess, "check_output") as cli,
              patch("builtins.print")):
            self.commands = cli.call_args_list
            cli.side_effect = [json.dumps(reply) for reply in responses]
            github_release.publish(folder, TAG, SHA, self.log)

    def draft(self, folder):
        def asset(name):
            data = (folder / name).read_bytes()
            return dict(name=name, size=len(data), state="uploaded", digest="sha256:" + hashlib.sha256(data).hexdigest())

        return dict(tag_name=TAG, id=42, draft=True, prerelease=False, body=(folder / "release.md").read_text(),
                    assets=[asset(ZIP), asset("SHA256SUMS")])

    def test_only_confirmed_build_artifacts_can_reach_github(self):
        folder = self.stage()
        for key, value in (("EXPECTED_DIGEST", "b" * 64), ("CONFIRMATION", "preview"),
                           ("GH_TOKEN", ""), ("GITHUB_ACTIONS", "false")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.publish(folder, **{key: value})
            self.assertFalse(self.commands)
        for name in (ZIP, "SHA256SUMS", "release.md", "extra.zip"):
            path = folder / name
            prior = path.read_bytes() if path.exists() else None
            path.write_bytes(b"changed")
            with self.subTest(file=name), self.assertRaises(ValueError):
                self.publish(folder)
            self.assertFalse(self.commands)
            if prior is None:
                path.unlink()
            else:
                path.write_bytes(prior)

    def test_confirmed_release_checks_annotated_tag_and_draft_before_publication(self):
        folder = self.stage()
        draft = self.draft(folder)
        tag = {"object": {"type": "tag", "sha": "c" * 40}}
        commit = {"object": {"type": "commit", "sha": SHA}}
        self.publish(folder, [tag, commit, [[]], "", [[], [draft]], tag, commit, dict(draft, draft=False)])
        args = [call.args[0] for call in self.commands]
        self.assertEqual(args[0][:3], ["gh", "api", f"repos/{REPO}/git/ref/tags/{TAG}"])
        self.assertEqual(args[1][2], f"repos/{REPO}/git/tags/{'c' * 40}")
        create = args[3]
        self.assertEqual(create[:4], ["gh", "release", "create", TAG])
        self.assertTrue({"--draft", "--verify-tag", REPO, str(folder / ZIP),
                         str(folder / "SHA256SUMS"), "--notes-file", str(folder / "release.md")} <= set(create))
        self.assertTrue({"PATCH", "draft=false", f"repos/{REPO}/releases/42"} <= set(args[-1]))
        self.assertNotIn("fixture", str(args))

    def test_existing_release_or_draft_and_moved_tag_never_get_written(self):
        folder = self.stage()
        commit = {"object": {"type": "commit", "sha": SHA}}
        moved = {"object": {"type": "commit", "sha": "b" * 40}}
        for response in ([moved], [commit, [[{"tag_name": TAG, "draft": False}]]],
                         [commit, [[], [{"tag_name": TAG, "draft": True}]]]):
            with self.subTest(response=response), self.assertRaises(ValueError):
                self.publish(folder, response)
            self.assertTrue(all(c.args[0][:2] == ["gh", "api"] and "PATCH" not in c.args[0] for c in self.commands))

    def test_do_not_publish_partial_tampered_or_ambiguous_drafts(self):
        folder = self.stage()
        draft = self.draft(folder)
        commit = {"object": {"type": "commit", "sha": SHA}}
        moved = {"object": {"type": "commit", "sha": "b" * 40}}
        a, b = draft["assets"]
        for drafts, ref in (([], commit), ([draft, draft], commit), ([draft], moved),
                            ([dict(draft, draft=False)], commit), ([dict(draft, body="wrong")], commit),
                            ([dict(draft, assets=[a])], commit), ([dict(draft, assets=[a, a])], commit),
                            ([dict(draft, assets=[a, dict(b, digest=None)])], commit),
                            ([dict(draft, assets=[dict(a, state="open"), b])], commit),
                            ([dict(draft, assets=[a, dict(b, size=0)])], commit)):
            with self.subTest(drafts=drafts, ref=ref), self.assertRaises(ValueError):
                self.publish(folder, [commit, [[]], "", [drafts], ref])
            self.assertNotIn("PATCH", str(self.commands))


class DispatchGuard(unittest.TestCase):
    def test_main_allows_only_an_exact_read_only_preview(self):
        preview = dict(ENV, CONFIRMATION="preview", GITHUB_REF="refs/heads/main")
        check_publish.verify(preview, SHA, PROJECT, github=True)
        for key, value in (("GITHUB_REF", "refs/heads/feature"), ("GITHUB_REF", "refs/tags/v0.2.0"),
                           ("CONFIRMATION", "release-mflux-runner"), ("GITHUB_EVENT_NAME", "push"),
                           ("GITHUB_REPOSITORY", "other/repo"), ("GITHUB_SHA", "b" * 40),
                           ("APPROVED_SHA", "b" * 40), ("APPROVED_SHA", SHA[:7])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_publish.verify(dict(preview, **{key: value}), SHA, PROJECT, github=True)
        for confirmation in ("preview", "publish-mflux-runner"):
            with self.assertRaises(ValueError):
                check_publish.verify(dict(preview, CONFIRMATION=confirmation), SHA, PROJECT)

    def test_github_and_registry_confirmations_are_not_interchangeable(self):
        check_publish.verify(ENV, SHA, PROJECT, github=True)
        check_publish.verify(dict(ENV, CONFIRMATION="preview"), SHA, PROJECT, github=True)
        for key, value in (("GITHUB_EVENT_NAME", "push"), ("GITHUB_REPOSITORY", "fork/repo"),
                           ("GITHUB_REF", "refs/heads/main"), ("GITHUB_REF", "refs/tags/v1.2.3-rc.1"),
                           ("APPROVED_SHA", SHA[:7]), ("GITHUB_SHA", "b" * 40),
                           ("CONFIRMATION", "publish-mflux-runner"), ("CONFIRMATION", "")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_publish.verify(dict(ENV, **{key: value}), SHA, PROJECT, github=True)
        for confirmation in ("release-mflux-runner", "preview"):
            with self.assertRaises(ValueError):
                check_publish.verify(dict(ENV, CONFIRMATION=confirmation), SHA, PROJECT)

    def test_a_candidate_is_not_a_stable_release_even_with_a_matching_ref(self):
        with self.assertRaises(ValueError):
            check_publish.verify(dict(ENV, GITHUB_REF=ENV["GITHUB_REF"] + "-rc.1"), SHA,
                                 dict(PROJECT, version="1.2.3-rc.1"), github=True)


class WorkflowPolicy(unittest.TestCase):
    path = ".github/workflows/release.yml"

    def setUp(self):
        self.files = {str(p.relative_to(ROOT)): p.read_bytes() for p in (ROOT / ".github/workflows").glob("*.yml")}

    def test_github_release_is_manually_dispatched_with_preview_by_default(self):
        self.assertIn(self.path, self.files.keys())
        check_ci(self.files)
        workflow = yaml.load(self.files[self.path], Loader=yaml.BaseLoader)
        trigger = workflow["on"]["workflow_dispatch"]
        self.assertEqual(trigger["inputs"]["confirmation"]["default"], "preview")
        self.assertEqual(trigger["inputs"]["approved_sha"]["required"], "true")

    def test_missing_release_workflow_cannot_go_unnoticed(self):
        self.files.pop(self.path, None)
        with self.assertRaises(ValueError):
            check_ci(self.files)

    def test_refuse_automatic_or_unverified_publication(self):
        self.assertIn(self.path, self.files.keys())
        for keys, replacement in (
            (("on",), {"push": {}}),
            (("on", "workflow_dispatch", "inputs", "confirmation", "default"), "release-mflux-runner"),
            (("permissions", "contents"), "write"),
            (("jobs", "build", "permissions"), {"contents": "write"}),
            (("jobs", "release", "needs"), "other"),
            (("jobs", "release", "if"), "always()"),
            (("jobs", "release", "steps", 0, "with", "ref"), "main"),
            (("jobs", "release", "steps", 0, "with", "persist-credentials"), "true"),
            (("jobs", "release", "steps", 0, "uses"), "actions/checkout@main"),
            (("jobs", "release", "steps", -1, "env", "GH_TOKEN"), "${{ secrets.COMFYUI_REGISTRY_ACCESS_TOKEN }}"),
            (("jobs", "release", "steps", -1, "env", "EXPECTED_DIGEST"), ""),
        ):
            config = yaml.load(self.files[self.path], Loader=yaml.BaseLoader)
            node = config
            for key in keys[:-1]:
                node = node[key]
            node[keys[-1]] = replacement
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                check_ci({**self.files, self.path: yaml.safe_dump(config).encode()})


if __name__ == "__main__":
    unittest.main()
