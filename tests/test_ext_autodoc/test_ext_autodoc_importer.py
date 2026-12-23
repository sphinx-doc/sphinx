from __future__ import annotations

import sys
from pathlib import Path

from sphinx.ext.autodoc._dynamic._importer import _import_module


def test_import_native_module_stubs(rootdir: Path) -> None:
    fish_licence_root = rootdir / 'test-ext-apidoc-duplicates'

    sys_path = list(sys.path)
    sys.path.insert(0, str(fish_licence_root))
    halibut = _import_module('fish_licence.halibut')
    sys.path[:] = sys_path

    assert halibut.__file__.endswith('halibut.pyi')
    assert halibut.__spec__.origin.endswith('halibut.pyi')

    halibut_path = Path(halibut.__file__).resolve()
    assert halibut_path.is_file()
    assert halibut_path == fish_licence_root / 'fish_licence' / 'halibut.pyi'


def test_import_native_module_stub_forward_references(rootdir: Path) -> None:
    fish_licence_root = rootdir / 'test-ext-apidoc-duplicates'
    sys.modules.pop('fish_licence.halibut', None)

    sys_path = list(sys.path)
    sys.path.insert(0, str(fish_licence_root))
    try:
        halibut = _import_module('fish_licence.halibut')
    finally:
        sys.path[:] = sys_path

    # PEP 561 stubs use postponed evaluation of annotations.
    assert halibut.Logic.__init__.__annotations__ == {
        'arg': 'Logic',
        'return': 'None',
    }
    assert halibut.Logic.clone.__annotations__ == {'return': 'Logic'}
