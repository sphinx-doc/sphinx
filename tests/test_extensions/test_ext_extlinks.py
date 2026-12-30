from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from sphinx.testing.util import SphinxTestApp


@pytest.mark.sphinx(
    'html',
    testroot='ext-extlinks-hardcoded-urls',
    confoverrides={'extlinks_detect_hardcoded_links': False},
)
def test_extlinks_detect_candidates(app: SphinxTestApp) -> None:
    app.build()
    assert app.warning.getvalue() == ''


@pytest.mark.sphinx('html', testroot='ext-extlinks-hardcoded-urls')
def test_replaceable_uris_emit_extlinks_warnings(app: SphinxTestApp) -> None:
    app.build()
    warning_output = app.warning.getvalue()

    # there should be exactly three warnings for replaceable URLs
    message = (
        "index.rst:%d: WARNING: hardcoded link 'https://github.com/sphinx-doc/sphinx/issues/1' "
        "could be replaced by an extlink (try using '%s' instead)"
    )
    assert message % (11, ':issue:`1`') in warning_output
    assert message % (13, ':issue:`inline replaceable link <1>`') in warning_output
    assert message % (15, ':issue:`replaceable link <1>`') in warning_output


@pytest.mark.sphinx(
    'html',
    testroot='ext-extlinks-hardcoded-urls-multiple-replacements',
)
def test_all_replacements_suggested_if_multiple_replacements_possible(
    app: SphinxTestApp,
) -> None:
    app.build()
    warning_output = app.warning.getvalue()
    # there should be six warnings for replaceable URLs, three pairs per link
    assert warning_output.count('WARNING: hardcoded link') == 6
    message = (
        "index.rst:%d: WARNING: hardcoded link 'https://github.com/octocat' "
        "could be replaced by an extlink (try using '%s' instead)"
    )
    assert message % (14, ':user:`octocat`') in warning_output
    assert message % (16, ':user:`inline replaceable link <octocat>`') in warning_output
    assert message % (18, ':user:`replaceable link <octocat>`') in warning_output
    message = (
        "index.rst:%d: WARNING: hardcoded link 'https://github.com/octocat' "
        "could be replaced by an extlink (try using '%s' instead)"
    )
    assert message % (14, ':repo:`octocat`') in warning_output
    assert message % (16, ':repo:`inline replaceable link <octocat>`') in warning_output
    assert message % (18, ':repo:`replaceable link <octocat>`') in warning_output


def test_check_uri_percent_escaping_and_fullmatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from docutils import nodes

    from sphinx.ext import extlinks

    warnings: list[str] = []
    monkeypatch.setattr(
        extlinks.logger,
        'warning',
        lambda msg, *args, **kwargs: warnings.append(msg % args),
    )

    checker = extlinks.ExternalLinksChecker.__new__(extlinks.ExternalLinksChecker)
    checker.config = SimpleNamespace(
        extlinks={
            'page': ('https://example.com/%s.html', None),
            'search': ('https://example.com/search?q=foo%%20%s', None),
            'lit': ('https://example.com/%%s/%s', None),
        }
    )

    # Trailing query string after base_uri suffix must not match.
    warnings.clear()
    checker.check_uri(
        nodes.reference('', 'https://example.com/bar.html?extra=1', refuri='https://example.com/bar.html?extra=1')
    )
    assert warnings == []

    # Exact suffix match still warns.
    warnings.clear()
    checker.check_uri(
        nodes.reference('', 'https://example.com/bar.html', refuri='https://example.com/bar.html')
    )
    assert len(warnings) == 1
    assert ':page:`bar`' in warnings[0]

    # Escaped %% in base_uri matches literal %.
    warnings.clear()
    checker.check_uri(
        nodes.reference('', 'https://example.com/search?q=foo%20bar', refuri='https://example.com/search?q=foo%20bar')
    )
    assert len(warnings) == 1
    assert ':search:`bar`' in warnings[0]

    # Escaped %%s must not be treated as a second %s placeholder (which crashed with re.error).
    warnings.clear()
    checker.check_uri(
        nodes.reference('', 'https://example.com/%s/bar', refuri='https://example.com/%s/bar')
    )
    assert len(warnings) == 1
    assert ':lit:`bar`' in warnings[0]
