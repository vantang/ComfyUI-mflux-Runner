# Maintainer release checklist

## Identity and scope

| Field | Release |
|---|---|
| Repository | `vantang/ComfyUI-mflux-Runner` |
| Publisher | `vantang` |
| Registry ID | `mflux-runner` |
| Display name | mflux Runner for Apple Silicon |
| Version source | `project.version` in [pyproject.toml](../pyproject.toml) and the bundled examples |
| Installation archive | `ComfyUI-mflux-Runner-vX.Y.Z.zip` |
| Release authorization | Separate approval for this version |
| Runtime | macOS on Apple Silicon, Python ≥3.11, ComfyUI ≥0.49.2 |
| Tested | Python 3.12.11, frontend 1.61.21, mflux 0.24.0, MLX 0.32.5 |

Obtain approval for every new release. The [v0.2.0 release](https://github.com/vantang/ComfyUI-mflux-Runner/releases/tag/v0.2.0) predates the GitHub release workflow. Leave that tag unchanged. Track GitHub publication, Registry submission and Registry activation separately.

**Listing copy**

> Requires an Apple Silicon Mac and native arm64 Python. Use 20 ComfyUI V3 nodes for local generation, editing, controls, upscaling and concept analysis. Chain compatible dynamic LoRAs and reuse your Klein Q8 workflows. See the model matrix for the seven combinations tested on an M5 and the 65 with offline checks only. Each image runs in its own worker so the model leaves memory when the job finishes. Outputs connect to native ComfyUI image nodes. Requires an existing local model and a compatible mflux installation.

Suggested topics include `comfyui`, `apple-silicon`, `mlx`, `mflux`, `flux2-klein` and `lora`. Use the [400 px icon](../assets/icon.png), [21∶9 banner](../assets/banner.png) and [workflow screenshot](../assets/workflow.png). The screenshot uses previously generated images with [Ars Niji Style / Klein4B by ArsMachina](https://civitai.com/models/729510?modelVersionId=2734452). Keep attribution with the image. Do not distribute any adapter or model files.

Runner's original code is offered under [MIT](../LICENSE). Installed mflux 0.24.0 and MLX 0.32.5 identify as MIT. The host ComfyUI is GPL-3.0. The package does not bundle these projects. Revisit the review if adding dependencies, model weights, third-party code or artwork.

## Local acceptance

1. Review [English](../README.md) and [Chinese](../README.zh-CN.md) docs, the [security boundary](../SECURITY.md), [validation evidence](../VALIDATION.md), [changes](../CHANGELOG.md) and both workflow families.
2. Run the [offline checks](../CONTRIBUTING.md). From a clean checkout, run `python -B scripts/check_release.py --rc 1 --output artifacts/rc1` for the first local candidate. Keep the target numeric version in the project and examples. The archive names mark the candidate. Only after acceptance, update the candidate text in both READMEs and the changelog, review the final commit and repeat without `--rc` in a separate directory. Each build produces a single-directory installation ZIP, a flat Registry preview ZIP, a full source ZIP, the exact commit and SHA-256 checksums.
3. From the output folder run `shasum -a 256 -c SHA256SUMS`. Extract the installation ZIP into an empty directory. Run the isolated check on that directory's plugin folder. The flat ZIP is an offline projection using tracked files and `.comfyignore`. The official publisher builds its own archive.
4. Review new and historical Git authorship, ignored paths and sensitive data before public disclosure. A local Git identity can include a personal email. Do not expose a private history without approval. Keep the accepted tree and release SHA linked if publication requires a different history.
5. Record real inference separately from simulated coverage. Confirm the owner has accepted the candidate before public release.
6. Check the Registry projection for both the pack and the version. The v0.2.1 candidate expects `supported_os = ["MacOS"]` and `supported_accelerators = []`. Keep the Apple Silicon requirement visible on the card. Run the [Metal restoration checks](REGISTRY.md) before reintroducing the GPU tag.

## Read-only rehearsal before tagging

Use [release.yml](../.github/workflows/release.yml) on `main` with the full reviewed commit ID in `APPROVED_SHA`. The workflow checks the SHA against the checkout and runs only the read-only build for this ref. It stages the installer, its checksum and preview notes linked to that commit. The ZIP keeps its versioned filename. It can differ from an older release with the same version because ZIP timestamps come from the commit.

```sh
gh workflow run release.yml --ref main -f approved_sha="${APPROVED_SHA:?Set the reviewed commit first}" -f confirmation=preview
```

Verify that the build succeeded and the release job was skipped. Download the run artifact and check `SHA256SUMS`. Neither public release nor Registry submission is permitted from `main`.

## GitHub Release after explicit approval

- [ ] Before tagging, confirm that [release.yml](../.github/workflows/release.yml) is on the default branch and in the accepted revision. [Manual dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) needs both. A push, a merge or a new tag by itself only runs tests.
- [ ] Verify CI on macOS and Linux. Check the public README images, raw icon and banner URLs, license, version, issues link and example links on the final main branch. Start the changelog with one nonempty `## X.Y.Z` section for this version. Its content becomes the public release notes.
- [ ] Create the final stable tag on the accepted commit. Verify its remote target and protect that exact tag against updates, force pushes and deletion. Previous version-specific rules do not cover new tags.
- [ ] Set `APPROVED_SHA` to the independently reviewed full 40-character commit ID. From the accepted checkout, dispatch a preview on the tag. The default preview has read-only repository permissions. Inspect the three files in the run artifact within three days. Check the notes, the installer and the single checksum with `shasum -a 256 -c SHA256SUMS`.

```sh
tag="v$(python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')"
test "$(git rev-parse "$tag^{commit}")" = "${APPROVED_SHA:?Set the accepted commit first}" &&
  gh workflow run release.yml --ref "$tag" -f approved_sha="$APPROVED_SHA" -f confirmation=preview
```

- [ ] With approval to publish that exact version, dispatch again on the same tag and commit. The read-only job rebuilds and tests the package. The write job downloads only that run's artifact, checks its digest and uses the [temporary repository token](https://docs.github.com/en/actions/concepts/security/github_token). No personal token or Registry secret is needed in this workflow.

```sh
gh workflow run release.yml --ref "$tag" -f approved_sha="$APPROVED_SHA" -f confirmation=release-mflux-runner
```

- [ ] Record the run, tag, resolved commit, release URL and SHA-256. The [release helper](../scripts/github_release.py) checks for existing releases and drafts, creates a [draft](https://cli.github.com/manual/gh_release_create), verifies both uploaded files and rechecks the tag before publication. Only the installation ZIP and `SHA256SUMS` are attached. The flat Registry preview and full source ZIP stay in the build job.
- [ ] If publication stops, inspect the run and the matching draft or public release before taking action. A failure after the final request can leave a published release. The workflow never replaces existing releases, deletes drafts or moves tags. Resolve an incomplete draft with owner approval. Verify the public downloads before submitting to the Registry.

## Comfy Registry after GitHub publication

- [ ] Confirm the public repository destination, publisher and Registry ID. Review the [Registry specifications](https://docs.comfy.org/registry/specifications), [publishing guide](https://docs.comfy.org/registry/publishing) and [security standards](https://docs.comfy.org/registry/standards).
- [ ] Review the official [publish action](https://github.com/Comfy-Org/publish-node-action), its checkout behavior and dependencies before granting a publishing credential. Set the protected environment variable `COMFY_PUBLISH_ACTION_SHA` to the full reviewed 40-character commit, using the official repository. The publisher fails closed if that pin is missing. Its checkout is untracked and excluded from the package. Any change to the accepted source needs a new review.
- [ ] Allow the new tag explicitly in the `comfy-registry` deployment policy. Keep the existing required review and environment secret `COMFYUI_REGISTRY_ACCESS_TOKEN`. Do not put credentials in files, logs or dispatch inputs.
- [ ] Manually dispatch `publish.yml` **on the final tag**, with the full approved SHA and confirmation `publish-mflux-runner`. The verification job checks the event, repository, version, ref, SHA and published GitHub release. The protected job checks out the same SHA. A push, pull request or tag alone cannot trigger a Registry submission.
- [ ] Record the Registry version and confirm it becomes **Active**. Submission success and activation are separate events. Investigate a rejected or already-existing version before any further submission.
- [ ] Compare all 20 IDs in [node_list.json](../node_list.json) with the version response and the search index. Verify first selection and re-selection in Manager. Record extraction separately from activation and any Apple Metal warning.
- [ ] Install from Manager into a fresh native Apple Silicon environment. Verify discovery, dependency guidance and example visibility. With explicit permission for inference, test 01, 08, image inputs and cancellation. Record the result and remaining limitations separately.

If a release has a defect, retain the previous evidence and use a new patch version for corrected immutable content. For a local rollback, stop the affected instance, remove only the candidate directory and restore the previous copy. Keep models, inputs, output and user workflows untouched.
