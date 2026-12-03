Release 9.3.0 (in development)
==============================

Dependencies
------------

Incompatible changes
--------------------

Deprecated
----------

Features added
--------------

Bugs fixed
----------

* #14770: Handle ``SOURCE_DATE_EPOCH`` consistently in existing timestamp
  consumers. Epoch zero is accepted, and values must use ASCII integer syntax.
  Gettext timestamps are calculated when the builder is initialized.
  Copyright ``%Y`` placeholders use the timestamp's UTC year directly,
  capped at the current local year, independently of surrounding punctuation.
  Copyright year ranges no longer end before their start year.
  See `discussion 13526
  <https://github.com/orgs/sphinx-doc/discussions/13526>`__.
  Document the existing static copyright correction behavior (#13231, #14657).
  Patch by Kilian Paul

* #14770: Reread cached documents and rewrite output when the effective
  ``SOURCE_DATE_EPOCH`` value changes between builds. Selected-file builds
  rebuild all output when read-affecting configuration, the extension list,
  or the epoch changes. Invalid filename selections preserve pending rebuilds.
  Patch by Kilian Paul

* #14769: Honor ``SOURCE_DATE_EPOCH`` in the Docutils :dudir:`date`
  directive and configured ``datestamp`` footers with Docutils versions
  before 1.0. Docutils 1.0 retains its native implementations.
  Patch by Kilian Paul
* #14797: Add missing hyphen to CVE and CWE role formats.
  Patch by Hugo van Kemenade
* #14822: LaTeX: duplicate destination warnings for wrapped long
  code lines since fancyvrb 4.8.
  Patch by Jean-François B.
* #14831: LaTeX: fix a lualatex build failure for French documents
  compiled with babel-french v4.1b 2026-11-01.
  Patch by Jean-François B.
* #14873: LaTeX: array roll-back is fatal on early TeXLive2026
  not updated to the June 2026 LaTeX release; and longtable
  roll-back causes a benign hyperref warning.
  Patch by Jean-François B.
* #3705: LaTeX: Place figure reference anchors above images in
  topics and sidebars.
  Patch by akoroderdeniteenfeld-sudo

Testing
-------

LaTeX CI is now done on Ubuntu 26.04LTS (``Resolute``).

* #14690: Fix test isolation issues caused by shared test directories and
  inherited ``NO_COLOR`` and ``NO_COLOUR`` environment variables.
  Patch by Kilian Paul

Release 9.2.0 (released Oct 20, 2026)
=====================================

Dependencies
------------

* #14762: Drop Python 3.12 support.
  Patch by Adam Turner.
* #14767: Support `Docutils 0.23`_. Patch by Adam Turner.

  .. _Docutils 0.23: https://docutils.sourceforge.io/RELEASE-NOTES.html#release-0-23-2026-05-27

Release 9.1.1 (released Oct 19, 2026)
=====================================

Bugs fixed
----------

* #14465: LaTeX: PDF build crash since LaTeX June 2026 release if tables are
  styled with ``'colorrows'`` (which is the default).
  Patch by Jean-François B.
* #14229: Fix JavaScript search for languages whose stemmer class name
  does not match the language name, such as Chinese (which reuses the
  English stemmer) and Dutch (which uses the Dutch Porter stemmer).
  Patch by Hugo van Kemenade
* Fixed support for Python 3.16 alpha 0 (changes in the ``enum`` module).
  Patch by Adam Turner


Release 9.1.0 (released Dec 31, 2025)
=====================================

Dependencies
------------

* #14153: Drop Python 3.11 support.
* #12555: Drop Docutils 0.20 support.
  Patch by Adam Turner

Features added
--------------

* Add :meth:`~sphinx.application.Sphinx.add_static_dir` for copying static
  assets from extensions to the build output.
  Patch by Jared Dillard

Bugs fixed
----------

* #14189: autodoc: Fix duplicate ``:no-index-entry:`` for modules.
  Patch by Adam Turner
* #13713: Fix compatibility with MyST-Parser.
  Patch by Adam Turner
* Fix tests for Python 3.15.
  Patch by Adam Turner
* #14089: autodoc: Fix default option parsing.
  Patch by Adam Turner
* Remove incorrect static typing assertions.
  Patch by Adam Turner
* #14050: LaTeXTranslator fails to build documents using the "acronym"
  standard role.
  Patch by Günter Milde
* LaTeX: Fix rendering for grid filled merged vertical cell.
  Patch by Tim Nordell
* #14228: LaTeX: Fix overrun footer for cases of merged vertical table cells.
  Patch by Tim Nordell
* #14207: Fix creating ``HTMLThemeFactory`` objects in third-party extensions.
  Patch by Adam Turner
* #3099: LaTeX: PDF build crashes if a code-block contains more than
  circa 1350 codelines (about 27 a4-sized pages at default pointsize).
  Patch by Jean-François B.
* #14064: LaTeX: TABs ending up in sphinxVerbatim fail to obey tab stops.
  Patch by Jean-François B.
* #14089: autodoc: Improve support for non-weakreferencable objects.
  Patch by Adam Turner
* LaTeX: Fix accidental removal at ``3.5.0`` (#8854) of the documentation of
  ``literalblockcappos`` key of  :ref:`'sphinxsetup' <latexsphinxsetup>`.
  Patch by Jean-François B.
