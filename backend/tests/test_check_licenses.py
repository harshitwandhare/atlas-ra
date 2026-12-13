import pytest

from scripts import check_licenses


def _package(field="License-Expression", value="MIT"):
    package = {
        "Name": "demo",
        "License-Expression": "UNKNOWN",
        "License-Classifier": "UNKNOWN",
        "License-Metadata": "UNKNOWN",
    }
    return {**package, field: value}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("License-Expression", "GPL-2.0-or-later"),
        ("License-Expression", "AGPL-3.0-only"),
        ("License-Expression", "SSPL-1.0"),
        ("License-Expression", "LGPL-2.1-only AND GPL-2.0-only"),
        ("License-Classifier", "GNU General Public License v3 (GPLv3)"),
        ("License-Classifier", "GNU Affero General Public License v3"),
        ("License-Metadata", "Server Side Public License"),
        ("License-Metadata", "GNU GENERAL PUBLIC LICENSE\nVersion 3\n"),
    ],
)
def test_copyleft_is_blocked(field, value):
    assert check_licenses.blocked_licence(_package(field, value))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("License-Expression", "MIT"),
        ("License-Expression", "MPL-2.0"),
        ("License-Expression", "LGPL-3.0-only"),
        ("License-Classifier", "GNU Lesser General Public License v3 (LGPLv3)"),
        ("License-Metadata", "GNU Library General Public License"),
        ("License-Metadata", "BSD License\n\nThis code is GPL-compatible.\n"),
        ("License-Metadata", ""),
    ],
)
def test_other_licences_pass(field, value):
    assert check_licenses.blocked_licence(_package(field, value)) is None


@pytest.mark.parametrize(
    ("packages", "expected"),
    [
        ([_package()], 0),
        ([_package(), _package(value="GPL-3.0-only")], 1),
        ([], 1),
    ],
)
def test_exit_code(monkeypatch, packages, expected):
    monkeypatch.setattr(check_licenses, "installed_packages", lambda: packages)
    assert check_licenses.main() == expected
