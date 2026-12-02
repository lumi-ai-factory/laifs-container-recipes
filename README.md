# LUMI AI Factory Container Recipes

**Container recipes and build scripts for LUMI AI Factory container images.**

This repository provides the infrastructure to build, customize, and release container images for the [LUMI AI Factory](https://lumi-ai-factory.eu/). The current images are designed for use on the [LUMI supercomputer](https://lumi-supercomputer.eu/) and are also published on [Docker Hub](https://hub.docker.com/u/lumiaifactory). The build process has been made as transparent as possible, enabling users to customize images for specific needs or fork the repository for creating images for other systems. The complete recipes of the released images are in the [GitHub releases](https://github.com/lumi-ai-factory/laifs-container-recipes/releases) of this repository.

---

## Overview

A **recipe** describes a set of container images, each built on the previous one. It consists of a Jinja2 template and a YAML variable file, which give the software versions and build settings. Rendering the template with the variables produces a **rendered recipe**: a single YAML file with the build steps, the filled-in Containerfiles and the documentation of the images. The build scripts build the images from the rendered recipe and record everything about the build next to it.

- **Convenience**: Change software versions or build parameters by editing the YAML variable files. The build regenerates all images and documentation.
- **Transparency**: Every build produces a complete record of the recipe, Containerfiles, logs, and SBOMs (see [Outputs](#outputs)).
- **Reproducibility**: The rendered recipe includes all necessary information to rebuild the images.
- **Integration**: Designed for easy integration with CI/CD pipelines for automated building and testing.

The recipes in this repository:

| Recipe | Images |
|---|---|
| [`lumi-multitorch`](recipes/lumi-multitorch/README.md) | The LUMI AI Factory images: ROCm, libfabric, MPICH, PyTorch and AI/ML libraries, released for LUMI and on Docker Hub |
| `simple-example` | A minimal example recipe of two images, a starting point for new recipes |

---

## Repository Structure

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
└── requirements.txt         # Python packages of the scripts
```

### Scripts

Run the scripts in the repository root. Those run by the release scripts are
called by the scripts a recipe includes in its build directory, e.g. the
post-build script of lumi-multitorch.

| Script | Purpose | Run by |
|---|---|---|
| **Building** | | |
| `build-wrapper` | Renders a recipe and builds its images: the usual entry point | you, CI |
| `render-recipe` | Renders a recipe template into a rendered recipe | `build-wrapper`, you |
| `build-images` | Builds the images of a rendered recipe | `build-wrapper`, you |
| **Releasing** | | |
| `j2render` | Renders a Jinja2 template with variables from YAML or JSON files | release scripts, you |
| `package_version_diff.py` | Lists the package changes between two SBOMs, as JSON | release scripts, CI |
| `test-image.sh` | Runs the image tests on a remote host | release scripts |
| **Security** | | |
| `scan-image` | Scans an image of the latest build with Grype and Trivy | you, release scripts |
| `sbom-to-cyclonedx` | Converts image SBOMs to CycloneDX, for vulnerability scanners | `scan-image`, you |
| `scan-summary` | Merges the Grype and Trivy reports of an image, as JSON | release scripts |
| **Maintenance** | | |
| `create-github-login` | Saves a GitHub token for builds that clone from GitHub | you |
| `podman-cache-stats` | Shows the size of the build cache mounts | you, `clean-build-cache` |
| `clean-build-cache` | Removes the Podman and Apptainer caches, for a build from scratch | you |

---

## Dependencies

The build environment requires:
- **Ubuntu 24.04 LTS**
- **Packages**:
  - `apptainer`
  - `buildah`
  - `jq`
  - `podman`
  - `python3-jinja2`
  - `python3-packaging`
  - `python3-ruamel.yaml`
  - `yq`: the Python `yq`, a YAML wrapper for `jq` (Ubuntu package `yq`)

The Python packages are also listed in `requirements.txt`, for `pip install -r requirements.txt`.

A recipe's release process may need more tools, see the recipe's README.

---

## Usage

Run the scripts in the repository root.

### Build Images

Use `build-wrapper` to render a recipe, build its images and document them:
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
This is the usual way to build a release. It:
- Creates a build directory `builds/<name>-<build tag>/`, where `<name>` is the name in the rendered recipe and `<build tag>` the start time of the build, e.g. `builds/simple-example-20261127_151352/`.
- Renders the recipe and its documentation.
- Builds all images of the recipe, reusing images from earlier builds whose Containerfiles haven't changed.
- Writes the files of each image, see [Outputs](#outputs).

The builds clone and download many repositories from GitHub, which rate-limits requests without authentication. To avoid hitting the limit, save a GitHub token first with `scripts/create-github-login`. The builds use it from `.github/auth/build.netrc`; without it, they run without credentials.

### Render a Recipe

To only render a recipe, for example to check the result of a change:
```bash
scripts/render-recipe $(date +"%Y%m%d_%H%M%S") \
  recipes/<recipe>/<recipe>-template.yaml.j2 \
  recipes/<recipe>/<recipe>-vars.yaml \
  [ recipes/<recipe>/<recipe>-readme.j2 ] \
  > <recipe>-rendered.yaml
```

### Build From a Rendered Recipe

`build-images` builds the images of a rendered recipe, for example one from an earlier build:
```bash
# Dry run: show the build commands
scripts/build-images commands <rendered recipe>.yaml

# Build the images, writing their files to an existing target directory
scripts/build-images build <rendered recipe>.yaml <target dir>

# Show the internal representation of the recipe
scripts/build-images dump <rendered recipe>.yaml
```

---

## Outputs

A build directory has:

| File | Content |
|---|---|
| `<name>-<build tag>.yaml` | The rendered recipe |
| `<name>-<build tag>.log` | Log of the whole build |
| `<name>-<build tag>.md` | Release README, if the recipe has a readme template |
| `<image>.Containerfile` | Containerfile of each image |
| `<image>.log` | Build log of each image |
| `<image>.json` | SBOM of each image: its Ubuntu and Python packages with their versions. Only for images whose Containerfile writes it to `/.sbom.json`, as the lumi-multitorch ones do |
| `<image>.md` | README of each image, with the checksums of its files |
| `<image>.tar` | OCI archive of each image |
| `<image>.sif` | Singularity Image Format (SIF) file of each image |

where `<image>` is `<image name>-<build tag>`. An image reused from an earlier build has only a `.log`, which names the reused image, and its `.json`, copied from the reused image.

A recipe can also include its own files in the `files:` section of its template, such as release notes or scripts for testing and releasing the images. `build-wrapper` writes them to the build directory. See the [lumi-multitorch README](recipes/lumi-multitorch/README.md) for an example.

---

## Contributing

We welcome contributions! Please open an [issue](https://github.com/lumi-ai-factory/laifs-container-recipes/issues) or submit a pull request.

---

## License

This project is licensed under the [MIT License](LICENSE).
