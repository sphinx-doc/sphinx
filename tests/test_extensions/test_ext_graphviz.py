"""Test sphinx.ext.graphviz extension."""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path
from subprocess import CalledProcessError, CompletedProcess
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from sphinx.builders.html import StandaloneHTMLBuilder
from sphinx.ext import graphviz
from sphinx.ext.graphviz import ClickableMapDefinition

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from sphinx.testing.util import SphinxTestApp


def _write_dot_outputs(args: list[str]) -> None:
    for arg in args:
        if arg.startswith('-o'):
            path = Path(arg[2:])
            if path.suffix == '.map':
                path.write_text(
                    '<map id="graph" name="graph">\n</map>', encoding='utf8'
                )
            else:
                path.write_bytes(b'graph')


@pytest.mark.sphinx(
    'html', testroot='ext-graphviz', srcdir='ext-graphviz-failed-output'
)
def test_graphviz_failed_output_is_not_cached(
    app: SphinxTestApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    (app.srcdir / 'index.rst').write_text(
        'Graphs\n======\n\n'
        '.. graphviz::\n\n   digraph valid { a -> b }\n\n'
        '.. graphviz::\n\n   digraph invalid {\n',
        encoding='utf8',
    )
    attempts = []

    def run(
        args: list[str], *, input: bytes, **_kwargs: Any
    ) -> CompletedProcess[bytes]:
        attempts.append(input)
        _write_dot_outputs(args)
        if b'invalid' in input:
            raise CalledProcessError(1, args, stderr=b'syntax error')
        return CompletedProcess(args, 0, stdout=b'', stderr=b'')

    monkeypatch.setattr(graphviz, 'subprocess', SimpleNamespace(run=run))
    image_dir = app.outdir / '_images'
    for build in (1, 2):
        app.build(force_all=True)
        assert app.warning.getvalue().count('dot exited with error') == build
        images = list(image_dir.glob('graphviz-*.png'))
        assert len(images) == 1
        assert list(image_dir.glob('*.png.map')) == [Path(f'{images[0]}.map')]

    assert len(attempts) == 3
    image_map = Path(f'{images[0]}.map')
    image_map.unlink()
    app.build(force_all=True)
    assert image_map.is_file()
    assert len(attempts) == 5


def _write_graphviz_project(srcdir: Path, **graphs: str) -> None:
    (srcdir / 'conf.py').write_text("extensions = ['sphinx.ext.graphviz']\n")
    toctree = ''.join(f'   {name}\n' for name in graphs)
    (srcdir / 'index.rst').write_text(f'Graphs\n======\n\n.. toctree::\n\n{toctree}')
    for name, code in graphs.items():
        (srcdir / f'{name}.rst').write_text(
            f'{name}\n{"=" * len(name)}\n\n.. graphviz::\n\n   {code}\n'
        )


@pytest.mark.parametrize(
    ('buildername', 'image_format'),
    [('html', 'png'), ('dirhtml', 'png'), ('html', 'svg')],
)
@pytest.mark.skipif(shutil.which('dot') is None, reason='graphviz dot is unavailable')
def test_graphviz_failed_document_is_retried(
    make_app: Callable[..., SphinxTestApp],
    tmp_path: Path,
    buildername: str,
    image_format: str,
) -> None:
    _write_graphviz_project(
        tmp_path, broken='digraph broken {', valid='digraph valid { a -> b }'
    )

    def build() -> SphinxTestApp:
        app = make_app(
            buildername,
            srcdir=tmp_path,
            confoverrides={'graphviz_output_format': image_format},
        )
        app.build()
        app.cleanup()
        return app

    app = build()
    assert 'dot exited with error' in app.warning.getvalue()
    assert isinstance(app.builder, StandaloneHTMLBuilder)
    broken_page = app.builder.get_output_path('broken')
    assert 'Graphviz diagram could not be rendered.' in broken_page.read_text(
        encoding='utf8'
    )
    valid_page = app.builder.get_output_path('valid')
    valid_mtime = valid_page.stat().st_mtime_ns
    (valid_image,) = (app.outdir / '_images').glob(f'graphviz-*.{image_format}')
    image_mtime = valid_image.stat().st_mtime_ns

    app = build()
    assert 'dot exited with error' in app.warning.getvalue()
    assert valid_page.stat().st_mtime_ns == valid_mtime
    assert valid_image.stat().st_mtime_ns == image_mtime

    (tmp_path / 'broken.rst').write_text(
        'broken\n======\n\n.. graphviz::\n\n   digraph fixed { a -> b }\n'
    )
    app = build()
    assert not app.warning.getvalue()
    content = broken_page.read_text(encoding='utf8')
    assert 'class="graphviz"' in content
    assert 'Graphviz diagram could not be rendered.' not in content
    fixed_mtime = broken_page.stat().st_mtime_ns

    app = build()
    assert not app.warning.getvalue()
    assert broken_page.stat().st_mtime_ns == fixed_mtime
    assert valid_page.stat().st_mtime_ns == valid_mtime
    assert valid_image.stat().st_mtime_ns == image_mtime


def test_graphviz_recovers_from_missing_dot_and_failed_page_write(
    make_app: Callable[..., SphinxTestApp],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_graphviz_project(
        tmp_path, one='digraph one { a -> b }', two='digraph two { a -> b }'
    )
    dot_available = False

    def run(args: list[str], **_kwargs: Any) -> CompletedProcess[bytes]:
        if not dot_available:
            raise FileNotFoundError
        _write_dot_outputs(args)
        return CompletedProcess(args, 0, stdout=b'', stderr=b'')

    monkeypatch.setattr(graphviz, 'subprocess', SimpleNamespace(run=run))

    def build() -> SphinxTestApp:
        app = make_app('html', srcdir=tmp_path)
        app.build()
        app.cleanup()
        return app

    for _ in range(2):
        app = build()
        assert app.warning.getvalue().count('cannot be run') == 1
    one = app.outdir / 'one.html'
    two = app.outdir / 'two.html'

    dot_available = True
    write_text = Path.write_text

    def fail_write(path: Path, *args: Any, **kwargs: Any) -> int:
        if path == one:
            raise PermissionError
        return write_text(path, *args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(Path, 'write_text', fail_write)
        app = build()
    assert 'error writing file' in app.warning.getvalue()
    assert 'Graphviz diagram could not be rendered.' in one.read_text(encoding='utf8')
    assert 'class="graphviz"' in two.read_text(encoding='utf8')
    two_mtime = two.stat().st_mtime_ns

    app = build()
    assert not app.warning.getvalue()
    assert 'class="graphviz"' in one.read_text(encoding='utf8')
    assert 'Graphviz diagram could not be rendered.' not in one.read_text(
        encoding='utf8'
    )
    assert two.stat().st_mtime_ns == two_mtime
    one_mtime = one.stat().st_mtime_ns

    app = build()
    assert not app.warning.getvalue()
    assert one.stat().st_mtime_ns == one_mtime


@pytest.mark.sphinx('html', testroot='ext-graphviz')
@pytest.mark.usefixtures('if_graphviz_found')
def test_graphviz_png_html(app: SphinxTestApp) -> None:
    app.build(force_all=True)

    content = (app.outdir / 'index.html').read_text(encoding='utf8')
    html = (
        r'<figure class="align-default" .*?>\s*'
        r'<div class="graphviz"><img .*?/></div>\s*<figcaption>\s*'
        r'<p><span class="caption-text">caption of graph</span>.*</p>\s*'
        r'</figcaption>\s*</figure>'
    )
    assert re.search(html, content, re.DOTALL)

    html = 'Hello <div class="graphviz"><img .*?/></div>\n graphviz world'
    assert re.search(html, content, re.DOTALL)

    html = (
        '<img src=".*?" alt="digraph foo {\nbaz -&gt; qux\n}" '
        'class="graphviz neato-graph" />'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'<figure class="align-right" .*?>\s*'
        r'<div class="graphviz"><img .*?/></div>\s*<figcaption>\s*'
        r'<p><span class="caption-text">on <em>right</em></span>.*</p>\s*'
        r'</figcaption>\s*</figure>'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'<div align=\"center\" class=\"align-center\">'
        r'<div class="graphviz"><img src=\".*\.png\" alt=\"digraph foo {\n'
        r'centered\n'
        r'}\" class="graphviz" /></div>\n</div>'
    )
    assert re.search(html, content, re.DOTALL)


@pytest.mark.sphinx(
    'html',
    testroot='ext-graphviz',
    confoverrides={'graphviz_output_format': 'svg'},
)
@pytest.mark.usefixtures('if_graphviz_found')
def test_graphviz_svg_html(app: SphinxTestApp) -> None:
    app.build(force_all=True)

    content = (app.outdir / 'index.html').read_text(encoding='utf8')

    html = (
        r'<figure class=\"align-default\" .*?>\n'
        r'<div class="graphviz"><object data=\".*\.svg\".*>\n'
        r'\s*<p class=\"warning\">digraph foo {\n'
        r'bar -&gt; baz\n'
        r'}</p></object></div>\n'
        r'<figcaption>\n'
        r'<p><span class=\"caption-text\">caption of graph</span>.*</p>\n'
        r'</figcaption>\n'
        r'</figure>'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'Hello <div class="graphviz"><object.*>\n'
        r'\s*<p class=\"warning\">graph</p></object></div>\n'
        r' graphviz world'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'<figure class=\"align-right\" .*\>\n'
        r'<div class="graphviz"><object data=\".*\.svg\".*>\n'
        r'\s*<p class=\"warning\">digraph bar {\n'
        r'foo -&gt; bar\n'
        r'}</p></object></div>\n'
        r'<figcaption>\n'
        r'<p><span class=\"caption-text\">on <em>right</em></span>.*</p>\n'
        r'</figcaption>\n'
        r'</figure>'
    )
    assert re.search(html, content, re.DOTALL)

    html = (
        r'<div align=\"center\" class=\"align-center\">'
        r'<div class="graphviz"><object data=\".*\.svg\".*>\n'
        r'\s*<p class=\"warning\">digraph foo {\n'
        r'centered\n'
        r'}</p></object></div>\n'
        r'</div>'
    )
    assert re.search(html, content, re.DOTALL)

    image_re = r'.*data="([^"]+)".*?digraph test'
    image_path_match = re.search(image_re, content, re.DOTALL)
    assert image_path_match

    image_path = image_path_match.group(1)
    image_content = (app.outdir / image_path).read_text(encoding='utf8')
    if sys.platform == 'win32':
        assert '".\\_static\\' not in image_content
        assert r'<ns0:image ns1:href="..\_static\images\test.svg"' in image_content
        assert r'<ns0:a ns1:href="..\_static\images\test.svg"' in image_content
    else:
        assert '"./_static/' not in image_content
        assert '<ns0:image ns1:href="../_static/images/test.svg"' in image_content
        assert '<ns0:a ns1:href="../_static/images/test.svg"' in image_content
    assert '<ns0:a ns1:href="..#graphviz"' in image_content


@pytest.mark.sphinx('latex', testroot='ext-graphviz')
@pytest.mark.usefixtures('if_graphviz_found')
def test_graphviz_latex(app: SphinxTestApp) -> None:
    app.build(force_all=True)

    content = (app.outdir / 'projectnamenotset.tex').read_text(encoding='utf8')
    macro = (
        '\\\\begin{figure}\\[htbp\\]\n\\\\centering\n\\\\capstart\n\n'
        '\\\\sphinxincludegraphics\\[\\]{graphviz-\\w+.pdf}\n'
        '\\\\caption{caption of graph}\\\\label{.*}\\\\end{figure}'
    )
    assert re.search(macro, content, re.DOTALL)

    macro = 'Hello \\\\sphinxincludegraphics\\[\\]{graphviz-\\w+.pdf} graphviz world'
    assert re.search(macro, content, re.DOTALL)

    macro = (
        '\\\\begin{wrapfigure}{r}{0pt}\n\\\\centering\n'
        '\\\\sphinxincludegraphics\\[\\]{graphviz-\\w+.pdf}\n'
        '\\\\caption{on \\\\sphinxstyleemphasis{right}}'
        '\\\\label{.*}\\\\end{wrapfigure}'
    )
    assert re.search(macro, content, re.DOTALL)

    macro = r'\{\\hfill\\sphinxincludegraphics\[\]{graphviz-.*}\\hspace\*{\\fill}}'
    assert re.search(macro, content, re.DOTALL)


@pytest.mark.sphinx('html', testroot='ext-graphviz', confoverrides={'language': 'xx'})
@pytest.mark.usefixtures('if_graphviz_found')
def test_graphviz_i18n(app: SphinxTestApp) -> None:
    app.build(force_all=True)

    content = (app.outdir / 'index.html').read_text(encoding='utf8')
    html = '<img src=".*?" alt="digraph {\n  BAR -&gt; BAZ\n}" class="graphviz" />'
    assert re.search(html, content, re.MULTILINE)


def test_graphviz_parse_mapfile() -> None:
    # empty graph
    code = '# digraph {\n# }\n'
    content = '<map id="%3" name="%3">\n</map>'
    cmap = ClickableMapDefinition('dummy.map', content, code)
    assert cmap.filename == 'dummy.map'
    assert cmap.id == 'grapvizb08107169e'
    assert len(cmap.clickable) == 0
    assert cmap.generate_clickable_map() == ''

    # normal graph
    code = 'digraph {\n  foo [href="https://www.google.com/"];\n  foo -> bar;\n}\n'
    content = (
        '<map id="%3" name="%3">\n'
        '<area shape="poly" id="node1" href="https://www.google.com/" title="foo" alt=""'
        ' coords="77,29,76,22,70,15,62,10,52,7,41,5,30,7,20,10,12,15,7,22,5,29,7,37,12,'
        '43,20,49,30,52,41,53,52,52,62,49,70,43,76,37"/>\n'
        '</map>'
    )
    cmap = ClickableMapDefinition('dummy.map', content, code)
    assert cmap.filename == 'dummy.map'
    assert cmap.id == 'grapvizff087ab863'
    assert len(cmap.clickable) == 1
    assert cmap.generate_clickable_map() == content.replace('%3', cmap.id)

    # inheritance-diagram:: sphinx.builders.html
    content = (
        '<map id="inheritance66ff5471b9" name="inheritance66ff5471b9">\n'
        '<area shape="rect" id="node1" title="Builds target formats from the reST sources."'
        ' alt="" coords="26,95,125,110"/>\n'
        '<area shape="rect" id="node5" title="Builds standalone HTML docs."'
        ' alt="" coords="179,95,362,110"/>\n'
        '<area shape="rect" id="node2" title="buildinfo file manipulator." '
        ' alt="" coords="14,64,138,80"/>\n'
        '<area shape="rect" id="node3" title="The container of stylesheets."'
        ' alt="" coords="3,34,148,49"/>\n'
        '<area shape="rect" id="node4" title="A StandaloneHTMLBuilder that creates all HTML'
        ' pages as &quot;index.html&quot; in" alt="" coords="395,64,569,80"/>\n'
        '<area shape="rect" id="node7" title="An abstract builder that serializes'
        ' the generated HTML." alt="" coords="392,95,571,110"/>\n'
        '<area shape="rect" id="node9" title="A StandaloneHTMLBuilder subclass that puts'
        ' the whole document tree on one" alt="" coords="393,125,570,141"/>\n'
        '<area shape="rect" id="node6" title="A builder that dumps the generated HTML'
        ' into JSON files." alt="" coords="602,80,765,95"/>\n'
        '<area shape="rect" id="node8" title="A Builder that dumps the generated HTML'
        ' into pickle files." alt="" coords="602,110,765,125"/>\n'
        '<area shape="rect" id="node10" title="The metadata of stylesheet."'
        ' alt="" coords="11,3,141,19"/>\n'
        '</map>'
    )
    cmap = ClickableMapDefinition('dummy.map', content, 'dummy_code')
    assert cmap.filename == 'dummy.map'
    assert cmap.id == 'inheritance66ff5471b9'
    assert len(cmap.clickable) == 0
    assert cmap.generate_clickable_map() == ''
