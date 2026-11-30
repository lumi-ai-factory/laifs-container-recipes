#!/usr/bin/env python3
"""List the package changes between two image SBOMs as JSON.

The SBOMs are the /.sbom.json files of the images, {manager: [{name,
version}]}, e.g. {"apt": [...], "pip": [...]}. The output has only the package
managers with changes:

    {"old": "<old SBOM file name>", "new": "<new SBOM file name>",
     "changes": {"<manager>": {"changed": [{"name", "old", "new"}],
                               "added": [{"name", "version"}],
                               "removed": [{"name", "version"}]}}}

Render it as Markdown with a template and scripts/j2render, e.g.
recipes/lumi-multitorch/templates/lumi-multitorch-package-changes.j2.

Usage: package_version_diff.py old.json new.json
"""

import json
import sys
from pathlib import Path


def load_packages(path):
    """Read an SBOM as {manager: {name: version}}"""
    with open(path, "r") as f:
        sbom = json.load(f)
    return {
        manager: {p["name"]: p["version"] for p in packages}
        for manager, packages in sbom.items()
    }


def diff_packages(old, new):
    """Changed, added and removed packages of each manager with changes"""
    changes = {}
    for manager in sorted(old.keys() | new.keys()):
        o, n = old.get(manager, {}), new.get(manager, {})
        diff = {
            "changed": [
                {"name": k, "old": o[k], "new": n[k]}
                for k in sorted(o.keys() & n.keys())
                if o[k] != n[k]
            ],
            "added": [{"name": k, "version": n[k]} for k in sorted(n.keys() - o.keys())],
            "removed": [{"name": k, "version": o[k]} for k in sorted(o.keys() - n.keys())],
        }
        if any(diff.values()):
            changes[manager] = diff
    return changes


def main(old_path, new_path):
    changes = diff_packages(load_packages(old_path), load_packages(new_path))
    json.dump(
        {"old": Path(old_path).name, "new": Path(new_path).name, "changes": changes},
        sys.stdout,
        indent=2,
    )
    print()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: package_version_diff.py old.json new.json", file=sys.stderr)
        sys.exit(1)

    main(sys.argv[1], sys.argv[2])
