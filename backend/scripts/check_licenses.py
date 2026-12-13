"""Fail when an installed dependency declares a GPL, AGPL or SSPL licence.

LGPL and permissive licences pass. Run it with pip-licenses available:

    uv run --with pip-licenses python scripts/check_licenses.py
"""

import json
import re
import subprocess
import sys

# The word boundary keeps LGPL out, and the lookbehinds do the same for the
# spelled-out Lesser and Library names.
_BLOCKED = re.compile(
    r"\b(?:A?GPL|SSPL)"
    r"|(?<!Lesser )(?<!Library )General Public License"
    r"|Server Side Public License",
    re.IGNORECASE,
)

_FIELDS = ("License-Expression", "License-Classifier", "License-Metadata")


def blocked_licence(package: dict[str, str]) -> str | None:
    """Return the blocked licence a package declares, or None.

    Some packages paste their whole licence file into the metadata, and that
    text can name the GPL in passing, so only the first line of a field counts.
    """
    for field in _FIELDS:
        value = package.get(field, "").strip()
        declared = value.splitlines()[0] if value else ""
        if _BLOCKED.search(declared):
            return declared
    return None


def installed_packages() -> list[dict[str, str]]:
    result = subprocess.run(
        [sys.executable, "-m", "piplicenses", "--format=json", "--from=all"],
        stdout=subprocess.PIPE,
        encoding="utf-8",
        check=True,
    )
    packages: list[dict[str, str]] = json.loads(result.stdout)
    return packages


def main() -> int:
    packages = installed_packages()
    if not packages:
        print("No packages found, so nothing was checked.")
        return 1

    blocked = [(p["Name"], licence) for p in packages if (licence := blocked_licence(p))]
    for name, licence in blocked:
        print(f"blocked: {name} ({licence})")
    print(f"Checked {len(packages)} packages, {len(blocked)} blocked.")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
