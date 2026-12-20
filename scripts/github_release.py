"""Stage one verified installer for GitHub. Only the publish command may write a release."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from .check_publish import MAIN, RELEASE, REPOSITORY, ROOT, verify_checkout


def installer(tag):
    return f"{REPOSITORY.split('/')[1]}-{tag}.zip"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def notes(tag, log, digest, *, preview_sha=None):
    sections = re.split(r"^## ([^\n]+)$", log, flags=re.MULTILINE)
    versions = [heading.split()[0] for heading in sections[1::2]]
    version = tag.removeprefix("v")
    if versions.count(version) != 1 or versions[0] != version or not sections[2].strip():
        raise ValueError(f"Expected one nonempty leading changelog section for {tag}")
    base = f"https://github.com/{REPOSITORY}"
    ref = preview_sha or tag

    def link(match):
        href = match.group(1)
        target = urlsplit(href)
        if target.scheme or target.netloc:
            return match.group()
        path = target.path or "CHANGELOG.md"
        kind = "tree" if (ROOT / path).is_dir() else "blob"
        return f"]({base}/{kind}/{ref}/{target._replace(path=path).geturl()})"

    changes = re.sub(r"\]\(([^)\s]+)\)", link, sections[2].strip())
    if preview_sha:
        changes = f"**Preview from main at `{preview_sha}`. For testing only.**\n\n{changes}"
    return (
        f"{changes}\n\n"
        f"Download **{installer(tag)}** and verify it with **SHA256SUMS**.\n\n"
        f"[Installation]({base}/blob/{ref}/README.md) · "
        f"[中文说明]({base}/blob/{ref}/README.zh-CN.md)\n\n"
        f"SHA-256 `{digest}`\n"
    )


def stage(folder: Path, tag, head, log, *, main_preview=False):
    """Leave source and Registry preview archives in the read-only build job."""
    archive = folder / installer(tag)
    if (folder / "COMMIT").read_text().strip() != head:
        raise ValueError("Installer build does not match the approved commit")
    digest = sha256(archive)
    line = f"{digest}  {archive.name}"
    listed = (folder / "SHA256SUMS").read_text().splitlines()
    if [entry for entry in listed if entry.endswith("  " + archive.name)] != [line]:
        raise ValueError("Installation archive failed its build checksum")
    body = notes(tag, log, digest, preview_sha=head if main_preview else None)
    out = folder / "github"
    out.mkdir()
    (out / archive.name).write_bytes(archive.read_bytes())
    (out / "SHA256SUMS").write_text(line + "\n", encoding="ascii")
    (out / "release.md").write_text(body, encoding="utf-8")
    return out


def api(path, *args):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPOSITORY}/{path}", *args], text=True))


def check_remote_tag(tag, head):
    target = api(f"git/ref/tags/{tag}")["object"]
    if target["type"] == "tag":
        target = api(f"git/tags/{target['sha']}")["object"]
    if target["type"] != "commit" or target["sha"] != head:
        raise ValueError("The remote tag no longer resolves to the approved commit")


def releases(tag):
    # A lookup by tag alone can miss unpublished drafts.
    pages = api("releases?per_page=100", "--paginate", "--slurp")
    return [r for page in pages for r in page if r["tag_name"] == tag]


def check_assets(release, tag, body, files, *, draft):
    if (release["tag_name"] != tag or release["draft"] is not draft or release["prerelease"]
            or release["body"].strip() != body.strip()):
        raise ValueError("Unexpected GitHub release metadata")
    assets = release["assets"]
    expected = {file.name: (file.stat().st_size, "sha256:" + sha256(file), "uploaded") for file in files}
    actual = {a["name"]: (a["size"], a.get("digest"), a["state"]) for a in assets}
    if len(assets) != len(expected) or actual != expected:
        raise ValueError("GitHub did not confirm both expected files, sizes and SHA-256 digests")


def publish(folder, tag, head, log):
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("CONFIRMATION") != RELEASE
            or not os.environ.get("GH_TOKEN")):
        raise ValueError("Only a confirmed GitHub Actions release can publish")
    archive, sums, description = folder / installer(tag), folder / "SHA256SUMS", folder / "release.md"
    files = {archive, sums, description}
    if set(folder.iterdir()) != files or any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Unexpected files in the release handoff")
    digest = sha256(archive)
    body = notes(tag, log, digest)
    if (digest != os.environ.get("EXPECTED_DIGEST")
            or sums.read_bytes() != f"{digest}  {archive.name}\n".encode()
            or description.read_bytes() != body.encode()):
        raise ValueError("The handoff differs from the verified build")

    check_remote_tag(tag, head)
    if releases(tag):
        raise ValueError("A release or draft already exists for this tag. Inspect it before proceeding.")
    subprocess.check_output([
        "gh", "release", "create", tag, "--repo", REPOSITORY, "--verify-tag", "--target", head,
        "--draft", "--title", f"mflux Runner {tag} for Apple Silicon", "--notes-file", str(description),
        str(archive), str(sums),
    ], text=True)
    matches = releases(tag)
    if len(matches) != 1:
        raise ValueError("Expected exactly one matching draft. Inspect GitHub Releases.")
    draft = matches[0]
    check_assets(draft, tag, body, [archive, sums], draft=True)
    check_remote_tag(tag, head)
    result = api(f"releases/{draft['id']}", "--method", "PATCH",
                 "-F", "draft=false", "-F", "prerelease=false", "-f", "make_latest=true")
    check_assets(result, tag, body, [archive, sums], draft=False)
    print(f"Verified https://github.com/{REPOSITORY}/releases/tag/{tag}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    for command in ("prepare", "publish"):
        commands.add_parser(command).add_argument("folder", type=Path)
    args = parser.parse_args()
    tag, head = verify_checkout(github=True)
    if args.command == "check":
        return
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if args.command == "publish":
        publish(args.folder, tag, head, log)
    else:
        out = stage(args.folder, tag, head, log, main_preview=os.environ["GITHUB_REF"] == MAIN)
        digest = sha256(out / installer(tag))
        print(f"{installer(tag)} SHA-256 {digest}")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"digest={digest}", file=output)


if __name__ == "__main__":
    main()
