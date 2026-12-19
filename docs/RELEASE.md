# Maintainer release checklist

## Identity and scope

| Field | Release |
|---|---|
| Repository | `vantang/ComfyUI-mflux-Runner` |
| Publisher | `vantang` |
| Registry ID | `mflux-runner` |
| Display name | mflux Runner for Apple Silicon |
| Project version | `0.1.0` |
| Candidate artifact suffix | `-v0.1.0-rc.1` |
| Final tag | `v0.1.0` |
| Runtime | macOS on Apple Silicon, Python ≥3.11, ComfyUI ≥0.49.2 |
| Tested | Python 3.12.11, frontend 1.61.21, mflux 0.24.0, MLX 0.32.5 |

The owner approved RC.1 for v0.1.0 on 2026-12-19. The candidate suffix belongs only to review artifacts. Use `python -B scripts/check_release.py --output artifacts/release` on the clean release commit for final ZIPs. Distribute the single-directory installation ZIP and its checksum. Keep the flat Registry preview for local verification. GitHub and Registry each have their own publication status.

**Listing copy**

> Run local FLUX.2 Klein 4B Q8 on Apple Silicon. Apply a dynamic LoRA, generate from text or a source image, and edit with up to two references. Each image runs in its own worker so the model leaves memory when the job finishes. Outputs connect to native ComfyUI image nodes. Requires an existing local model and a compatible mflux installation.

Suggested topics include `comfyui`, `apple-silicon`, `mlx`, `mflux`, `flux2-klein` and `lora`. Use the [400 px icon](../assets/icon.png), [21∶9 banner](../assets/banner.png) and [workflow screenshot](../assets/workflow.png). The screenshot uses previously generated images with [Ars Niji Style / Klein4B by ArsMachina](https://civitai.com/models/729510?modelVersionId=2734452). Keep attribution with the image. Do not distribute any adapter or model files.

Runner's original code is offered under [MIT](../LICENSE). Installed mflux 0.24.0 and MLX 0.32.5 identify as MIT. The host ComfyUI is GPL-3.0. The package does not bundle these projects. Revisit the review if adding dependencies, model weights, third-party code or artwork.

## Local acceptance

1. Review [English](../README.md) and [Chinese](../README.zh-CN.md) docs, the [security boundary](../SECURITY.md), [validation evidence](../VALIDATION.md), [changes](../CHANGELOG.md) and both workflow families.
2. Run the [offline checks](../CONTRIBUTING.md). From a clean checkout, run `python -B scripts/check_release.py --output artifacts/review --rc 1`. This produces a single-directory installation ZIP, a flat Registry preview ZIP, a full source ZIP, the exact commit and SHA-256 checksums.
3. From the output folder run `shasum -a 256 -c SHA256SUMS`. Extract the installation ZIP into an empty directory. Run the isolated check on that directory's plugin folder. The flat ZIP is an offline projection using tracked files and `.comfyignore`. The official publisher builds its own archive.
4. Review new and historical Git authorship, ignored paths and sensitive data before public disclosure. A local Git identity can include a personal email. Do not expose a private history without approval. Keep the accepted tree and release SHA linked if publication requires a different history.
5. Record real inference separately from simulated coverage. Confirm the owner has accepted the candidate before public release.

## After explicit approval

- [ ] Confirm the public repository destination, publisher and Registry ID. Review the [Registry specifications](https://docs.comfy.org/registry/specifications), [publishing guide](https://docs.comfy.org/registry/publishing) and [security standards](https://docs.comfy.org/registry/standards).
- [ ] Review the official [publish action](https://github.com/Comfy-Org/publish-node-action), its checkout behavior and dependencies before granting a publishing credential. Set the protected environment variable `COMFY_PUBLISH_ACTION_SHA` to the full reviewed 40-character commit, using the official repository. The publisher fails closed if that pin is missing. Its checkout is untracked and excluded from the package. Any change to the accepted source needs a new review.
- [ ] Verify CI on macOS and Linux. Check the public README images, raw icon and banner URLs, license, version, changelog, issues link and example links on the final main branch.
- [ ] Protect the final tag and the `comfy-registry` environment. Configure authorized reviewers and the environment secret `COMFYUI_REGISTRY_ACCESS_TOKEN` in GitHub. Do not put credentials in files, logs or dispatch inputs.
- [ ] Create the final tag on the approved commit. Publish the GitHub release for that tag. Record the tag's resolved commit and the release link. Publishing a GitHub release does not submit the Registry package.
- [ ] Manually dispatch `publish.yml` **on the final tag**, with the full approved SHA and confirmation `publish-mflux-runner`. The verification job checks the event, repository, version, ref, SHA and published GitHub release. The protected job checks out the same SHA. A push, pull request or tag alone cannot trigger a Registry submission.
- [ ] Record the Registry version and confirm it becomes **Active**. Submission success and activation are separate events. Investigate a rejected or already-existing version before any further submission.
- [ ] Inspect the listing for all four expected IDs, `RunnerKleinQ8`, `RunnerDynamicLoRA`, `RunnerGenerate` and `RunnerEdit`. Record extraction separately from activation.
- [ ] Install from Manager into a fresh native Apple Silicon environment. Verify discovery, dependency guidance and example visibility. With explicit permission for inference, test 01, 08, image inputs and cancellation. Record the result and remaining limitations separately.

If a release has a defect, retain the previous evidence and use a new patch version for corrected immutable content. For a local rollback, stop the affected instance, remove only the candidate directory and restore the previous copy. Keep models, inputs, output and user workflows untouched.
