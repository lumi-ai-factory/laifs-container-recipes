#!/usr/bin/env python3
"""List the package changes between two image SBOMs as JSON.

The SBOMs are the /.sbom.json files of the images, {manager: [{name,
version}]}, e.g. {"apt": [...], "pip": [...]}. The output has only the package
managers with changes, and only the groups with packages:

    {"old": "<old SBOM file name>", "new": "<new SBOM file name>",
     "changes": {"<manager>": {"added": [{"name", "version"}],
                               "removed": [{"name", "version"}],
                               "downgraded": [{"name", "old", "new"}],
                               "upgraded": [{"name", "old", "new"}],
                               "changed": [{"name", "old", "new"}]}}}

The versions of a changed package are compared by the rules of its package
manager: Debian's for apt (dpkg --compare-versions), PEP 440 for pip (the
packaging library). "changed" has those that can't be compared, e.g. of
another package manager, or a version that isn't valid by the rules.

Render it as Markdown with a template and scripts/j2render, e.g.
recipes/lumi-multitorch/templates/lumi-multitorch-package-changes.j2.

Usage: package_version_diff.py old.json new.json
"""

import json
import subprocess
import sys
from pathlib import Path

from packaging.version import InvalidVersion, Version


def load_packages(path):
    """Read an SBOM as {manager: {name: version}}"""
    with open(path, "r") as f:
        sbom = json.load(f)
    return {
        manager: {p["name"]: p["version"] for p in packages}
        for manager, packages in sbom.items()
    }


def is_upgrade(manager, old, new):
    """True if new is a later version than old, False if an earlier one,
    None if they can't be compared"""
    if manager == "apt":
        try:
            result = subprocess.run(["dpkg", "--compare-versions", new, "gt", old])
        except OSError:
            return None
        return {0: True, 1: False}.get(result.returncode)
    if manager == "pip":
        try:
            old_version, new_version = Version(old), Version(new)
        except InvalidVersion:
            return None
        if old_version == new_version:
            return None
        return new_version > old_version
    return None


def diff_packages(old, new):
    """Added, removed, downgraded, upgraded and otherwise changed packages
    of each manager with changes"""
    changes = {}
    for manager in sorted(old.keys() | new.keys()):
        o, n = old.get(manager, {}), new.get(manager, {})
        diff = {
            "added": [{"name": k, "version": n[k]} for k in sorted(n.keys() - o.keys())],
            "removed": [{"name": k, "version": o[k]} for k in sorted(o.keys() - n.keys())],
            "downgraded": [],
            "upgraded": [],
            "changed": [],
        }
        for k in sorted(o.keys() & n.keys()):
            if o[k] != n[k]:
                kind = {True: "upgraded", False: "downgraded", None: "changed"}[
                    is_upgrade(manager, o[k], n[k])]
                diff[kind].append({"name": k, "old": o[k], "new": n[k]})
        diff = {kind: packages for kind, packages in diff.items() if packages}
        if diff:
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
