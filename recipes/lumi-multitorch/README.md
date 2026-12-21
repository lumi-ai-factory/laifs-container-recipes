# Recipe lumi-multitorch

The LUMI AI Factory container images for the LUMI supercomputer and its AMD
Instinct MI250X GPUs (`gfx90a`). There are six images, each built on the
previous one:

| Image | Adds | Containerfile template |
|---|---|---|
| `rocm` | ROCm on Ubuntu | [rocm/Ubuntu2404_Rocm7](../../containerfiles/rocm/Ubuntu2404_Rocm7) |
| `libfabric` | libfabric for Slingshot | [libfabric/Ubuntu_Rocm_Slingshot](../../containerfiles/libfabric/Ubuntu_Rocm_Slingshot) |
| `mpich` | MPICH, RCCL's network plugin and benchmarks | [mpich/Ubuntu_Rocm_Slingshot](../../containerfiles/mpich/Ubuntu_Rocm_Slingshot) |
| `torch` | PyTorch, built from source, and its companion libraries | [torch/Venv_Torch_From_Src](../../containerfiles/torch/Venv_Torch_From_Src) |
| `full` | AI and ML libraries | [full/Rocm_Multipurpose](../../containerfiles/full/Rocm_Multipurpose) |
| `plus` | Experimental software | [plus/Plus](../../containerfiles/plus/Plus) |

The versions and the GPU architecture (`gpu_arch`) are in
[lumi-multitorch-vars.yaml](lumi-multitorch-vars.yaml).
The README of each release lists them in detail.

## Files

| File | Content |
|---|---|
| `lumi-multitorch-template.yaml.j2` | Recipe template |
| `lumi-multitorch-vars.yaml` | Versions and settings, see [Variables](#variables) |
| `lumi-multitorch-readme.j2` | Release README template |
| `files/*.sh.j2` | Release script templates, see [Releasing](#releasing) |
| `templates/*.j2` | Report templates |

## Variables

In the vars file, each image under `images:` has a Containerfile template
(`template`, under [containerfiles/](../../containerfiles/)) and a list of
components. Each field of a component becomes a build ARG
`<NAME>_<FIELD>`: for example, `version` of `triton` becomes
`TRITON_VERSION` in
[containerfiles/torch/Venv_Torch_From_Src](../../containerfiles/torch/Venv_Torch_From_Src#L51).
Values can refer to other fields of the same component as `{field}`, e.g.
`"amdrocm-core-sdk{version}-{gpu_arch}"`, and lists are joined with spaces.

These fields only describe the component in the READMEs:

| Field | Use |
|---|---|
| `title` | Name in the READMEs; components without one aren't listed |
| `note` | Replaces "from <repo>", e.g. `"PyTorch's ROCm build, from {pip_url}"` |
| `show_version` | `false` leaves out the version |

A component is listed as `<title> <version> (<note>)`. For example, the
torch image's component

```yaml
- name: triton
  title: "Triton"
  note: "PyTorch's ROCm build, pip package {package}, from {pip_url}"
  package: "triton-rocm"
  version: "3.8.0"
  pip_url: "https://download.pytorch.org/whl/rocm7.14/"
```

is listed as "Triton 3.8.0 (PyTorch's ROCm build, pip package triton-rocm,
from https://download.pytorch.org/whl/rocm7.14/)" and becomes the build ARGs
`TRITON_PACKAGE`, `TRITON_VERSION` and `TRITON_PIP_URL`.

Component names must be unique across all images, since the template
(`comps.<name>`) and the build ARGs use the name alone. The `full`
component has the settings of the full image:

| Field of `full` | Use |
|---|---|
| `gpu_arch` | GPU architecture of the packages built from source |
| `max_jobs` | Parallel compile jobs of those builds, empty for one per CPU core |
| `apt_packages`, `pip_packages` | Extra Ubuntu and Python packages |

## Names

The recipe name ends with a **software digest** of the main software
versions, computed from the vars file, for example
`lumi-multitorch-u24r714f21m50t214`:

| Part | Meaning |
|---|---|
| `u24` | Ubuntu 24.04 |
| `r714` | ROCm 7.14 |
| `f21` | libfabric 2.1 |
| `m50` | MPICH 5.0 |
| `t214` | PyTorch 2.14 |

| Name | Example | Used for |
|---|---|---|
| Release ID | `lumi-multitorch-u24r714f21m50t214-20261130_120000` | build directory, GitHub release, git tag, release directory on LUMI |
| Image | `lumi-multitorch-full-u24r714f21m50t214-20261130_120000` | image files in the build directory |

## Building

```bash
scripts/build-wrapper lumi-multitorch
```

An image is rebuilt only if its Containerfile or a base image's has
changed, e.g. after a new version in the vars file. Otherwise the earlier
image gets the new build tag. To rebuild all images:
```bash
LAIFS_CONTAINER_RECIPES_FORCE_BUILD=true scripts/build-wrapper lumi-multitorch
```

### Official builds

Before a build for a release, clean the build cache. Even a forced rebuild
reuses Podman's cached steps, such as `apt-get install`, so the images
wouldn't get the latest security updates.

```bash
scripts/clean-build-cache --dry-run    # show what would be removed
scripts/clean-build-cache              # remove it, after a confirmation
scripts/build-wrapper lumi-multitorch
```

For the current account, `clean-build-cache` removes:
- all Podman images, containers and cached build steps (`podman system reset`)
- the cache mounts (`RUN --mount=type=cache`), such as ccache, unless
  given `--keep-mounts`
- Apptainer's layer cache, which grows by several GiB per build, and
  `tmp/apptainer`

It shows the sizes first and doesn't run during a build.

- **Push earlier builds first:** it removes all of the account's images,
  including builds not yet on Docker Hub and other projects' images. The
  script lists the builds since the latest release tag, which are probably
  not released yet. Use an account only for the builds.
- **Keeping the cache mounts is fine:** ccache reuses objects only for
  identical inputs, and without it source builds such as PyTorch's take
  much longer.

## Releasing

Four scripts in the build directory, `builds/<release>/`, release the
build. Two accounts run them: the **builder**, which has the images in its
Podman storage, and the **admin**, which has SSH access to LUMI and the
GitHub permissions.

| Script | Account | What it does |
|---|---|---|
| `<release>-post.sh` | builder | Fills in the previous release and the full image's package changes in the release notes, scans the full image for vulnerabilities, and runs the tests if `.env` exists |
| `<release>-test.sh` | any account with SSH access to LUMI | Tests the full image on LUMI, results in `<release>-tests.md` |
| `<release>-push.sh` | builder | Pushes the images to Docker Hub and writes their digests to `.digest` files |
| `<release>-release.sh` | admin | Publishes the release |

### Requirements

- **`.env`** in the repository root, copied from
  [.env.example](../../.env.example): the Slurm account and SSH access to
  LUMI.
- **`releases/`:** a clone of
  [laifs-container-recipes-release-artifacts](https://github.com/lumi-ai-factory/laifs-container-recipes-release-artifacts),
  with the previous release's SBOM and, after the release, the new one's
  files.
- **Builder:** `podman login docker.io` with push access, and the images in
  its Podman storage until they're pushed: don't run `podman system reset`,
  `podman image prune` or `scripts/clean-build-cache` before. Check them
  with `podman images 'lumi-multitorch-*-<digest>'`. The vulnerability scan
  downloads about 5 GB of databases to `tmp/scan/cache/`.
- **Admin:**
  - read and write access to the build directory
  - `rsync`, `ssh`, `git`, `jq`, `python3` and `gh`, logged in with `gh auth login`
    with access to create releases
  - push access to the repository, for the release tag
  - membership of the `appl_laifs` group on LUMI

### Steps

1. **Post-build, as the builder:** fetch the release tags, update
   `releases/` and run the post-build script:
   ```bash
   git fetch --tags
   git -C releases pull
   cd builds/<release>
   bash <release>-post.sh
   ```
   It fills in the previous release (the latest release tag before this
   build, not counting hotfixes) and the full image's package changes in the
   release notes, and scans the full image for vulnerabilities to
   `<release>-scan.md`. If `.env` exists, it also runs the tests; otherwise
   run `bash <release>-test.sh` later from an account that can reach LUMI.
   To scan again, e.g. after a delay, delete `<release>-scan.md` and run the
   script again.
2. **Notes:**
   - In `<release>-release.md`, fill in "Major updates" and "Other changes".
     For the first release of the recipe, remove the `<PACKAGE-CHANGES>`
     line.
   - In `<release>-scan.md`, replace the `<SCAN-NOTES>` line with notes on
     the vulnerabilities, e.g. why a fix isn't included or why an advisory
     doesn't apply.

   The release script refuses to publish while either line is there.
3. **Push, as the builder:**
   ```bash
   bash <release>-push.sh
   ```
   It pushes each image to `docker.io/lumiaifactory/lumi-multitorch` with
   three tags, `<image>-<digest>-<build tag>`, `<image>-<digest>` and
   `<image>`, and writes each image's digest to a `.digest` file.
4. **Publish, as the admin:**
   ```bash
   bash <release>-release.sh
   ```
   It checks that the notes are filled in and that the images are on Docker
   Hub with the pushed digests, and warns if the scan is more than 3 days
   old. Then it:
   - tags the build's commit, from `<release>.log`, with the release ID and
     pushes the tag
   - adds the full image's Docker Hub digest and SIF checksum to its
     CycloneDX SBOM
   - writes the checksums of the published files to `<release>.sha256`
   - uploads the files to `/appl/local/laifs/containers/<release>/` on LUMI
   - creates the GitHub release
   - commits the text files to `releases/`
5. **Release artifacts, as the admin:**
   ```bash
   git -C releases push
   ```

The Docker Hub repository and the directory on LUMI are set in the vars
file: `release_registry_host`, `release_registry_namespace` and
`release_base_dir`.

### Release files

In addition to the files of every build (see the
[repository README](../../README.md#outputs)), a release has:

| File | Content |
|---|---|
| `<release>-release.md` | Release notes, with the package changes of the full image |
| `<release>-scan.md` | Known critical and high vulnerabilities of the full image, with the notes on them (experimental) |
| `lumi-multitorch-full-<digest>-<build tag>.cdx.json` | SBOM of the full image in CycloneDX format, for vulnerability scanners, with the image's digest on Docker Hub and its SIF file's SHA-256 (experimental) |
| `lumi-multitorch-<image>-<digest>-<build tag>.digest` | Digest of each image's manifest on Docker Hub, e.g. for `podman pull docker.io/lumiaifactory/lumi-multitorch@<digest>` |
| `<release>-tests.md` | Test results of the full image |
| `<release>.sha256` | Checksums of the published files, written by the release script |
