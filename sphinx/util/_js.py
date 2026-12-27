"""Helpers for machine-readable license metadata in JavaScript assets."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Final

# LibreJS license tags map SPDX identifiers to the canonical magnet link and
# the identifier required by LibreJS (which is not always the SPDX identifier).
_LICENSES: Final = {
    'BSD-2-Clause': (
        'magnet:?xt=urn:btih:87f119ba0b429ba17a44b4bffcab33165ebdacc0&dn=freebsd.txt',
        'BSD-2-Clause',
        '2007-2026 by the Sphinx team (see AUTHORS file)',
    ),
    'BSD-3-Clause': (
        'magnet:?xt=urn:btih:c80d50af7d3db9be66a4d0a86db0286e4fd33292&dn=bsd-3-clause.txt',
        'BSD-3-Clause',
        '2001-2025 Snowball contributors',
    ),
    'MIT': (
        'magnet:?xt=urn:btih:d3d9a9a6595521f9666a5e94cc830dab83b65699&dn=expat.txt',
        'Expat',
        '2010 Wouter van der Graaf',
    ),
}

LICENSE_TAG_END: Final = '// @license-end\n'


def license_header(spdx_id: str) -> str:
    """Return a LibreJS and REUSE license header for a JavaScript script."""
    magnet, librejs_id, copyright_text = _LICENSES[spdx_id]
    return (
        f'// @license {magnet} {librejs_id}\n'
        f'// SPDX-FileCopyrightText: {copyright_text}\n'
        f'// SPDX-License-Identifier: {spdx_id}\n'
    )
