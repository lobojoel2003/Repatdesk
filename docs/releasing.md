# Versioning and releases

## Versions

Repatdesk follows [Semantic Versioning](https://semver.org):

- **MAJOR** for changes that need manual steps or break compatibility,
- **MINOR** for new features,
- **PATCH** for fixes.

The single source of truth is `__version__` in `repatdesk/__init__.py`. Tags are `vMAJOR.MINOR.PATCH`
(pre-releases such as `v1.1.0-rc.1` are published as GitHub pre-releases and do not move `latest`).

## Build numbers

Every image records:

| Field | Source | Where to see it |
| --- | --- | --- |
| Version | `repatdesk/__init__.py` | sidebar, `/healthz`, `manage.py buildinfo`, image label |
| Build number | GitHub Actions run number | sidebar, `/healthz`, `buildinfo`, image tag `build-N` |
| Commit | `GITHUB_SHA` | `/healthz`, `buildinfo`, `org.opencontainers.image.revision` |
| Build date | UTC time of the build | `/healthz`, `org.opencontainers.image.created` |

## Cutting a release

1. Make sure `main` is green.
2. Bump `__version__` in `repatdesk/__init__.py`.
3. In `CHANGELOG.md`, move the **Unreleased** entries under a new `## [X.Y.Z] - YYYY-MM-DD` heading
   and update the comparison links at the bottom.
4. Commit (`Release vX.Y.Z`), then tag and push:

   ```bash
   git tag -a vX.Y.Z -m "Repatdesk vX.Y.Z"
   git push origin main vX.Y.Z
   ```

The [release workflow](../.github/workflows/release.yml) then:

1. checks that the tag matches `__version__` and that the changelog has a section for it,
2. runs the full CI workflow,
3. builds `linux/amd64` and `linux/arm64` images and pushes them to
   `ghcr.io/lobojoel2003/repatdesk` as `X.Y.Z`, `X.Y`, `X`, `latest` and `build-N`, with SBOM and
   provenance attestations,
4. creates the GitHub Release with the changelog section, install instructions and these assets:
   `docker-compose.yml` and `env.example` pinned to the new image, a source archive and
   `SHA256SUMS`.

To republish an existing tag (for example after fixing the workflow), run the workflow manually
from the Actions tab with the tag as input.
