import unittest

from scripts.check_publish import verify
from scripts.check_release import artifact_stem


class ReleaseGuard(unittest.TestCase):
    def test_release_and_candidate_names(self):
        self.assertEqual(artifact_stem("0.1.0"), "ComfyUI-mflux-Runner-v0.1.0")
        self.assertEqual(artifact_stem("0.1.0", 1), "ComfyUI-mflux-Runner-v0.1.0-rc.1")
        for rc in (0, -1):
            with self.subTest(rc=rc), self.assertRaises(ValueError):
                artifact_stem("0.1.0", rc)

    def test_exact_approved_tag_only(self):
        head = "a" * 40
        project = {"name": "mflux-runner", "version": "0.1.0"}
        env = dict(
            GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_REPOSITORY="vantang/ComfyUI-mflux-Runner",
            CONFIRMATION="publish-mflux-runner",
            GITHUB_REF="refs/tags/v0.1.0",
            GITHUB_SHA=head,
            APPROVED_SHA=head,
        )
        verify(env, head, project)
        for key, value in (
            ("GITHUB_EVENT_NAME", "push"),
            ("GITHUB_REPOSITORY", "other/repo"),
            ("GITHUB_REF", "refs/heads/main"),
            ("GITHUB_REF", "refs/tags/v0.1.1"),
            ("CONFIRMATION", ""),
            ("GITHUB_SHA", "b" * 40),
            ("APPROVED_SHA", head[:7]),
            ("APPROVED_SHA", "b" * 40),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                verify(dict(env, **{key: value}), head, project)
        with self.assertRaises(ValueError):
            verify(dict(env, GITHUB_SHA="abc", APPROVED_SHA="abc"), "abc", project)
