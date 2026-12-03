# Recipe lumi-multitorch

The LUMI AI Factory container images: six images for the LUMI supercomputer,
each built on the previous one.

| Image | Adds | Containerfile template |
|---|---|---|
| `rocm` | ROCm on Ubuntu | [rocm/Ubuntu2404_Rocm7](../../containerfiles/rocm/Ubuntu2404_Rocm7) |
| `libfabric` | libfabric with Slingshot (CXI) support | [libfabric/Ubuntu_Rocm_Slingshot](../../containerfiles/libfabric/Ubuntu_Rocm_Slingshot) |
| `mpich` | MPICH with GPU support, the AWS-OFI-NCCL plugin for RCCL, RCCL tests and OSU benchmarks | [mpich/Ubuntu_Rocm_Slingshot](../../containerfiles/mpich/Ubuntu_Rocm_Slingshot) |
| `torch` | PyTorch, built from source, with Triton, TorchAudio, TorchCodec and TorchVision | [torch/Venv_Torch_From_Src](../../containerfiles/torch/Venv_Torch_From_Src) |
| `full` | A selection of AI and ML libraries, some built from source for the MI250X GPUs | [full/Rocm_Multipurpose](../../containerfiles/full/Rocm_Multipurpose) |
| `plus` | Experimental software, not for production use | [plus/Plus](../../containerfiles/plus/Plus) |

The versions are in [lumi-multitorch-vars.yaml](lumi-multitorch-vars.yaml).
The README of each release lists them in detail.

## Files

| File | Content |
|---|---|
| `lumi-multitorch-template.yaml.j2` | Recipe template |
| `lumi-multitorch-vars.yaml` | Software versions and build settings, see [Variables](#variables), and where releases are published |
| `lumi-multitorch-readme.j2` | Template of the release README |
| `files/post.sh.j2`, `files/test.sh.j2`, `files/push.sh.j2`, `files/release.sh.j2` | Templates of the post-build, test, push and release scripts, included in the recipe, see [Releasing](#releasing) |
| `templates/lumi-multitorch-package-changes.j2` | Template of the package changes in the release notes, rendered by the post-build script |
| `templates/lumi-multitorch-scan-results.j2` | Template of the vulnerability scan in the release notes, rendered by the post-build script |

## Variables

In the vars file, the images are under `images:`, by their names. Each has
a Containerfile template (`template`, a path under
[containerfiles/](../../containerfiles/), in a directory named after the
image) and a list of components. Each field of a component becomes a build ARG
`<NAME>_<FIELD>` of the image, for example `version` of `triton` becomes
`TRITON_VERSION` in the torch image's template,
[containerfiles/torch/Venv_Torch_From_Src](../../containerfiles/torch/Venv_Torch_From_Src#L51).
A few fields only document the component in the READMEs and aren't passed
to the build:

| Field | Use |
|---|---|
| `title` | Name in the READMEs. Components without one aren't listed. |
| `note` | Replaces the "from <repo>" part, e.g. `"PyTorch's ROCm build, from {pip_url}"`. It can refer to other fields as `{field}`. |
| `show_version` | `false` leaves out the version |

A component is listed as `<title> <version> (<note>)`, for example
"Triton 3.7.1 (PyTorch's ROCm build, pip package triton-rocm, from
https://download.pytorch.org/whl/rocm7.2/)".

Component names are unique across the images: the template finds a
component by its name alone (`comps.<name>`), and the build ARGs are named
after it. An image and a component can share a name, for example the `full`
image and its `full` component, which has the settings of the whole image:

| Field of `full` | Use |
|---|---|
| `gpu_arch` | GPU architecture of the packages built from source |
| `max_jobs` | Parallel compile jobs of those builds, empty for one per CPU core |
| `apt_packages`, `pip_packages` | Extra Ubuntu and Python packages |

## Names

The recipe name ends with a **software digest** of the major software
versions, for example `lumi-multitorch-u24r72f21m50t213`:

| Part | Meaning |
|---|---|
| `u24` | Ubuntu 24.04 |
| `r72` | ROCm 7.2 |
| `f21` | libfabric 2.1 |
| `m50` | MPICH 5.0 |
| `t213` | PyTorch 2.13 |

The template computes it from the versions in the vars file. A release ID
adds the build tag, for example
`lumi-multitorch-u24r72f21m50t213-20261130_120000`, and is also the name of
the build directory, the GitHub release and its git tag, and the release
directory on LUMI. Image names have the image between the two, for example
`lumi-multitorch-full-u24r72f21m50t213-20261130_120000`.

## Building

```bash
scripts/build-wrapper lumi-multitorch
```

An image is rebuilt only if its Containerfile, or that of one of its base
images, has changed since an earlier build, for example because of a new
version in the vars file. Otherwise the earlier image is reused and tagged
with the new build tag. To rebuild all images anyway:
```bash
LAIFS_CONTAINER_RECIPES_FORCE_BUILD=true scripts/build-wrapper lumi-multitorch
```

### Official builds

Clean the Podman build cache before a build for an official release. A
forced rebuild alone isn't enough: Podman still reuses the cached result of
each Containerfile step that hasn't changed, such as `apt-get update` and
`apt-get install`, so the images would keep the Ubuntu and Python packages
of an earlier build instead of getting the latest security updates.

```bash
scripts/clean-build-cache --dry-run    # show what would be removed
scripts/clean-build-cache              # remove it, after a confirmation
scripts/build-wrapper lumi-multitorch  # builds all images, as none are left to reuse
```

`clean-build-cache` removes, for the current account:
- all Podman images, containers and cached build steps (`podman system reset`);
- the cache mounts (`RUN --mount=type=cache`), such as ccache;
- Apptainer's cache of the image layers exported as SIF files;
- `tmp/apptainer`, Apptainer's temp directory when `/tmp` is too small.

It shows the sizes first, and refuses to run while a build is running.

- **Release earlier builds first.** `podman system reset` removes all images
  of the account, including those of earlier builds that haven't been
  pushed to Docker Hub yet (see [Releasing](#releasing)), and those of other
  projects. The script lists the images built after the latest release tag,
  which probably aren't released yet. Run the builds with an account that's
  used only for them.
- **Keeping the cache mounts is fine:** `--keep-mounts` keeps them. ccache
  reuses compiled objects only for identical inputs, so it doesn't change
  the result, and without it the builds that compile from source, such as
  PyTorch's, take much longer. Apptainer's cache doesn't change the result
  either, but it grows by several GiB with every build.

## Releasing

A build directory has four scripts for releasing the build, which run in
the build directory, `builds/<release>/`. They're run by two accounts: the
**builder**, which built the images and has them in its Podman storage, and
the **admin**, which has the SSH access to LUMI and the GitHub permissions.

| Script | Account | What it does |
|---|---|---|
| `<release>-post.sh` | builder | Finds the previous release from the git tags and fills it in the release notes, fills in the package changes of the full image since the previous release in place of the `<PACKAGE-CHANGES>` line, scans the full image for known vulnerabilities in place of the `<SCAN-RESULTS>` line, and runs `<release>-test.sh` if `.env` exists |
| `<release>-test.sh` | any account with SSH access to LUMI | Runs the tests of the full image on LUMI with `scripts/test-image.sh` and writes the results to `<release>-tests.md` |
| `<release>-push.sh` | builder | Pushes the images to Docker Hub |
| `<release>-release.sh` | admin | Publishes the release, see below |

### Requirements

- **Site settings:** `.env` in the repository root, copied from
  [.env.example](../../.env.example): the Slurm account and SSH access for
  the tests and the upload to LUMI.
- **Release artifacts:** a clone of
  [laifs-container-recipes-release-artifacts](https://github.com/lumi-ai-factory/laifs-container-recipes-release-artifacts)
  in `releases/`. The post-build script reads the previous release's SBOM
  from it, and the release script commits the new release's files to it.
- **Images in Podman:** the push script pushes the images to Docker Hub
  from the builder's Podman storage, by their names and build tag, e.g.
  `lumi-multitorch-full-<digest>:<build tag>`. Don't remove the images
  (`podman rmi`, `podman image prune`, `podman system reset`,
  `scripts/clean-build-cache`) before they're pushed. Check that they're
  there with `podman images 'lumi-multitorch-*-<digest>'`.
- **Builder account:** `podman login docker.io` with push access to the
  registry. For the vulnerability scan, the post-build script runs Grype and
  Trivy with Podman (`scripts/scan-image`), which download their
  vulnerability databases, about 5 GB, to `tmp/scan/cache/`.
- **Admin account:**
  - read and write access to the build directory, for the checksums and the
    release archive;
  - `rsync`, `ssh`, `git` and the GitHub CLI `gh`, logged in with
    `gh auth login` with access to create releases;
  - membership of the `appl_laifs` group on LUMI, which the release files
    get.

### Steps

1. **Post-build:** fetch the release tags and update `releases/`, then run
   the post-build script in the build directory:
   ```bash
   git fetch --tags
   git -C releases pull
   cd builds/<release>
   bash <release>-post.sh
   ```
   The previous release is the release tag `lumi-multitorch-<digest>-<build tag>`
   with the latest build tag before this build's. Other tags, such as those
   of hotfixes, don't count.

   If `.env` exists, the post-build script also runs the tests. Otherwise run
   `bash <release>-test.sh` later, from an account that can reach LUMI.
2. **Release notes:** fill in the "Major updates" and "Other changes"
   sections of `<release>-release.md`. The post-build script fills in the
   package changes in place of the `<PACKAGE-CHANGES>` line, before or after
   you edit the notes. If it can't, because the previous release or its
   files in `releases/` aren't found, the line stays and the release script
   refuses to publish. For the first release of the recipe, remove the line.

   After the package changes, the post-build script adds the known critical
   and high vulnerabilities of the full image, by package. Write notes on
   them in place of the `<SCAN-NOTES>` line, e.g. why a package with a fix
   isn't updated, or that an advisory doesn't apply to the image. The release
   script refuses to publish while the line is there. If the scan fails, the
   `<SCAN-RESULTS>` line stays; run the post-build script again. To scan
   again later, e.g. because the release is delayed, put the
   `<SCAN-RESULTS>` line back in place of the "Vulnerability scan" section
   and run the post-build script.
3. **Tag:** tag the commit the images were built from with the release ID,
   as an annotated tag, and push the tag. The commit is in the build log,
   `<release>.log`.
   ```bash
   git tag -a <release> -m "Release <release>" <commit>
   git push origin <release>
   ```
   The post-build script of the next release finds this release by its tag.
4. **Push the images, as the builder:** in the build directory, run
   ```bash
   bash <release>-push.sh
   ```
   It checks that all images are in the builder's Podman storage, then
   pushes each to Docker Hub, `docker.io/lumiaifactory/lumi-multitorch`,
   with three tags: the build (`<image>-<digest>-<build tag>`), the latest
   build of the digest (`<image>-<digest>`) and the latest build (`<image>`).
5. **Publish, as the admin:** in the build directory, run
   ```bash
   bash <release>-release.sh
   ```
   This:
   - stops before publishing anything if the previous release, the package
     changes or the vulnerability scan aren't filled in the release notes,
     the notes on the scan aren't written (`<SCAN-NOTES>`), or an image's
     build tag isn't on Docker Hub, i.e. the push script hasn't run;
   - warns if the vulnerability scan is more than 3 days old, and asks
     whether to publish it anyway when run in a terminal;
   - writes the checksums of the files to publish to `<release>.sha256`, so
     that they include the edited release notes and the test results;
   - uploads the SIF images and the other files to the release directory on
     LUMI, `/appl/local/laifs/containers/<release>/`;
   - creates the GitHub release with the release notes and an archive of the
     text files;
   - copies the text files to `releases/` and commits them there.
6. **Release artifacts, as the admin:** push the commit in `releases/`:
   ```bash
   git -C releases push
   ```

The Docker Hub repository and the directory on LUMI are set in the vars
file: `release_registry_host`, `release_registry_namespace` and
`release_base_dir`.

### Release Files

In addition to the files of every build (see the
[repository README](../../README.md#outputs)), a release has:

| File | Content |
|---|---|
| `<release>-release.md` | Release notes, with the package changes and the vulnerability scan of the full image |
| `lumi-multitorch-full-<digest>-<build tag>-changes.json` | The same package changes as JSON |
| `lumi-multitorch-full-<digest>-<build tag>-scan.json` | Known vulnerabilities of the full image, of all severities, with their titles and links, merged from the Grype and Trivy reports by `scripts/scan-summary` |
| `lumi-multitorch-full-<digest>-<build tag>.cdx.json` | SBOM of the full image in CycloneDX format, for vulnerability scanners |
| `<release>-tests.md` | Test results of the full image |
| `<release>.sha256` | Checksums of the published files, written by the release script |
