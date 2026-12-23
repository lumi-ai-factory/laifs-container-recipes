# LUMI AI Factory Container Recipes

The recipes and scripts to build, customize and release the container images of the [LUMI AI Factory](https://lumi-ai-factory.eu/). The images are for the [LUMI supercomputer](https://lumi-supercomputer.eu/) and are also on [Docker Hub](https://hub.docker.com/u/lumiaifactory). You can customize them or fork the repository to build images for other systems. The complete recipes of the released images are in the [GitHub releases](https://github.com/lumi-ai-factory/laifs-container-recipes/releases).

## Overview

A **recipe** describes a set of container images, each built on the previous one. It consists of a Jinja2 template and a YAML variable file, which give the software versions and build settings. Rendering the template with the variables produces a **rendered recipe**: a single YAML file with the build steps, the filled-in Containerfiles and the documentation of the images. The build scripts build the images from the rendered recipe and record everything about the build next to it.

- **Convenience**: Change software versions or build parameters by editing the YAML variable files. The build regenerates all images and documentation.
- **Transparency**: Every build records its rendered recipe, Containerfiles, logs and SBOMs, which show what each image was built from and what it contains (see [Outputs](#outputs)).
- **Reproducibility**: Rebuilding from a rendered recipe gives the same software versions. Ubuntu packages and unpinned Python dependencies are the latest at the time of the rebuild.

The recipes in this repository:

| Recipe | Images |
|---|---|
| [`lumi-multitorch`](recipes/lumi-multitorch/README.md) | The LUMI AI Factory images: ROCm, libfabric, MPICH, PyTorch and AI/ML libraries, released for LUMI and on Docker Hub |
| [`simple-example`](recipes/simple-example/) | A minimal example recipe of two images, a starting point for new recipes |

## Repository structure

```
.
├── builds/                  # Build directories, one per build (not in git)
├── containerfiles/          # Containerfile templates, by image type
├── recipes/
│   ├── components.j2        # Shared Jinja2 macros for recipe templates
│   └── <recipe>/            # For example lumi-multitorch/ or simple-example/
│       ├── <recipe>-template.yaml.j2  # Recipe template
│       ├── <recipe>-vars.yaml       # Variables: software versions and build settings
│       ├── <recipe>-readme.j2       # Optional template of the release README
│       ├── files/           # Optional templates of files included in the recipe
│       └── templates/       # Optional templates rendered after the build
├── releases/                # Optional clone of a release artifacts repository (not in git)
├── scripts/                 # Scripts for building, releasing and scanning the images, see below
├── tmp/                     # Temporary files, e.g. Apptainer's when /tmp is too small, and scan results (not in git)
├── .env.example             # Site specific settings for testing and releasing, copy to .env
├── .github/auth/build.netrc # GitHub token of the builds, see create-github-login (not in git)
└── requirements.txt         # Python packages of the scripts
```

### Scripts

`test-image` is run only by the release scripts, which a recipe writes to
its build directory, such as the lumi-multitorch post-build script.
`scan-summary` is run by `scan-report`.

| Script | Purpose |
|---|---|
| **Building** | |
| `build-wrapper` | Renders a recipe and builds its images |
| `render-recipe` | Renders a recipe template |
| `build-images` | Builds the images of a rendered recipe |
| `list-packages` | Lists the packages of an image for its SBOM, run inside the image |
| **Releasing** | |
| `j2render` | Renders a Jinja2 template with YAML or JSON variables |
| `package-changes` | Lists the package changes between two SBOMs |
| `package-versions` | Lists the package versions of the supported releases |
| `test-image` | Tests an image on a remote host |
| **Security** | |
| `scan-image` | Scans an image with Grype and Trivy |
| `sbom-to-cyclonedx` | Converts SBOMs to CycloneDX |
| `scan-report` | Scans an image and writes the vulnerability report |
| `scan-summary` | Merges the Grype and Trivy reports of an image |
| **Maintenance** | |
| `create-github-login` | Saves a GitHub token for the builds |
| `podman-cache-stats` | Shows the size of the build cache |
| `podman-remove-images` | Removes the Podman images of builds by build tag |
| `clean-build-cache` | Removes the Podman and Apptainer caches |

## Dependencies

The build environment requires:
- **Ubuntu 24.04 LTS**
- **Packages**:
  - `apptainer`
  - `git`
  - `jq`
  - `podman`
  - `python3-jinja2`
  - `python3-packaging`
  - `python3-ruamel.yaml`
  - `yq`: the Python `yq`, a YAML wrapper for `jq` (Ubuntu package `yq`)

The Python packages are also listed in `requirements.txt`, for `pip install -r requirements.txt`. Grype and Trivy need no installation: `scan-image` runs them with Podman.

A recipe's release process may need more tools, see the recipe's README.

## Usage

Run the scripts in the repository root.

### Build images

Use `build-wrapper` to render a recipe, build its images and document them. This is the usual way to build a release:
```bash
scripts/build-wrapper <recipe>    # for example lumi-multitorch
```
It reads `recipes/<recipe>/<recipe>-template.yaml.j2`, `<recipe>-vars.yaml` and, if it exists, `<recipe>-readme.j2`. To use other files, give their paths instead:
```bash
scripts/build-wrapper \
  recipes/<recipe>/<recipe>-template.yaml.j2 \
  recipes/<recipe>/<recipe>-vars.yaml \
  recipes/<recipe>/<recipe>-readme.j2
```
`build-wrapper`:
- Creates a build directory `builds/<name>-<build tag>/`, where `<name>` is the name in the rendered recipe and `<build tag>` the start time of the build, e.g. `builds/simple-example-20261127_151352/`.
- Renders the recipe and its documentation.
- Builds all images of the recipe, reusing images from earlier builds whose Containerfiles haven't changed.
- Writes the files of each image, see [Outputs](#outputs).

The builds clone and download many repositories from GitHub, which rate-limits requests without authentication. To avoid hitting the limit, save a GitHub token first with `scripts/create-github-login`. The builds use it from `.github/auth/build.netrc`; without it, they run without credentials.

### Render a recipe

To only render a recipe, for example to check the result of a change:
```bash
scripts/render-recipe $(date +"%Y%m%d_%H%M%S") \
  recipes/<recipe>/<recipe>-template.yaml.j2 \
  recipes/<recipe>/<recipe>-vars.yaml \
  [ recipes/<recipe>/<recipe>-readme.j2 ] \
  > <recipe>-rendered.yaml
```

### Build from a rendered recipe

`build-images` builds the images of a rendered recipe, for example one from an earlier build:
```bash
# Dry run: show the build commands
scripts/build-images commands <rendered recipe>.yaml

# Build the images, writing their files to an existing target directory
scripts/build-images build <rendered recipe>.yaml <target dir>

# Show the internal representation of the recipe
scripts/build-images dump <rendered recipe>.yaml
```

### Scan an image

`scan-image` scans an image of a build for known vulnerabilities, with Grype and Trivy:
```bash
scripts/scan-image [image] [build dir]    # default: the full image of the latest build
```
It shows the high and critical findings, or all with `-a`, and writes the reports with all severities to `tmp/scan/<build>/`.

`scan-report` scans an image the same way and writes the vulnerability report as Markdown, as the lumi-multitorch post-build script does for a release:
```bash
scripts/scan-report [image] [build dir]   # writes tmp/scan/<build>/<build>-scan.md
```

## Outputs

A build directory has:

| File | Content |
|---|---|
| `<name>-<build tag>.yaml` | The rendered recipe |
| `<name>-<build tag>.log` | Log of the whole build |
| `<name>-<build tag>.md` | Release README, if the recipe has a readme template |
| `<image>.Containerfile` | Containerfile of each image |
| `<image>.log` | Build log of each image |
| `<image>.json` | SBOM of each image: its Ubuntu and Python packages with their versions |
| `<image>.md` | README of each image, with the checksums of its files |
| `<image>.tar` | OCI archive of each image |
| `<image>.sif` | Singularity Image Format (SIF) file of each image |

where `<image>` is `<image name>-<build tag>`. The SBOM is written by `scripts/list-packages`, run in the image. An image reused from an earlier build has only a `.log`, which names the reused image, and its `.json`.

A recipe can also include its own files in the `files:` section of its template, such as release notes or scripts for testing and releasing the images. `build-wrapper` writes them to the build directory. See the [lumi-multitorch README](recipes/lumi-multitorch/README.md) for an example.

## Contributing

We welcome contributions! Please open an [issue](https://github.com/lumi-ai-factory/laifs-container-recipes/issues) or submit a pull request.

## License

This project is licensed under the [MIT License](LICENSE).
