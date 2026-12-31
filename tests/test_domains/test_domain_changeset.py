"""Tests for version directives and changeset registration."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from sphinx import addnodes
from sphinx.testing import restructuredtext

if TYPE_CHECKING:
    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx('html', testroot='_blank')
@pytest.mark.parametrize(
    ('directive', 'label'),
    [
        ('version-added', 'Added in versions'),
        ('versionchanged', 'Changed in versions'),
        ('deprecated', 'Deprecated since versions'),
        ('version-removed', 'Removed in versions'),
    ],
)
def test_other_versions(app: SphinxTestApp, directive: str, label: str) -> None:
    text = (
        f'.. {directive}:: 3.12 Fix *parsing*.\n'
        '   :others: 3.11.4, 3.10.12, 3.12, 3.11.4\n'
    )
    tree = restructuredtext.parse(app, text)
    (node,) = tree.findall(addnodes.versionmodified)
    assert node['version'] == '3.12'
    assert node.astext() == f'{label} 3.12, 3.11.4, and 3.10.12: Fix parsing.'
    domain = app.env.domains.changeset_domain
    for version in ('3.12', '3.11.4', '3.10.12'):
        (change,) = domain.get_changesets_for(version)
        assert change.content == node.astext()
    assert not domain.get_changesets_for('3.11')

    domain.clear_doc('index')
    assert not any(domain.changesets.values())


@pytest.mark.sphinx('html', testroot='_blank')
def test_repeated_primary_version(app: SphinxTestApp) -> None:
    tree = restructuredtext.parse(app, '.. versionadded:: 2.0\n   :others: 2.0\n')
    (node,) = tree.findall(addnodes.versionmodified)
    assert node.astext() == 'Added in version 2.0.'
    assert len(app.env.domains.changeset_domain.get_changesets_for('2.0')) == 1


@pytest.mark.sphinx('html', testroot='_blank', confoverrides={'language': 'fr'})
def test_localized_version_list(app: SphinxTestApp) -> None:
    text = '.. version-deprecated:: 2.0\n   :others: 1.9.2\n'
    tree = restructuredtext.parse(app, text)
    (node,) = tree.findall(addnodes.versionmodified)
    assert '2.0 et 1.9.2' in node.astext()


@pytest.mark.sphinx('html', testroot='_blank')
@pytest.mark.parametrize('others', ['', '1.0,', '1.0, , 0.9'])
def test_missing_version(app: SphinxTestApp, others: str) -> None:
    restructuredtext.parse(app, f'.. version-added:: 2.0\n   :others: {others}\n')
    assert 'expected a comma-separated list of versions' in app.warning.getvalue()
    assert not app.env.domains.changeset_domain.changesets
