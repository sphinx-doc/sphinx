:mod:`sphinx.ext.translationprogress` -- Note on incomplete translations
=======================================================================

.. module:: sphinx.ext.translationprogress
   :synopsis: Show a note on documents that are not fully translated

.. versionadded:: 9.3

This extension helps projects that publish translations in progress.
It adds a note at the top of every document that is not fully translated,
telling the reader how much of the document is translated.

Enable this extension by adding ``'sphinx.ext.translationprogress'`` to
the :confval:`extensions` list in your :file:`conf.py`:

.. code-block:: python

    extensions = [
        ...,
        'sphinx.ext.translationprogress',
    ]

The extension uses the translation progress that Sphinx calculates while
applying translations, so it does nothing for documents without a locale
directory (see :ref:`intl`).  Documents that are fully translated, or that
contain no translatable content, do not get a note.

.. note::

    The note text is not translated by the extension itself.  Use
    :confval:`translation_progress_note_message` together with ``sphinx-intl``
    or a custom catalog to show a translated note.


Configuration
-------------

.. confval:: translation_progress_note_message
   :type: :code-py:`str`
   :default: :code-py:`'This document is not fully translated. Translation progress: {translated} of {total} messages ({percent}).'`

   The text of the note.  The following placeholders are replaced with
   the numbers for each document:

   * ``{translated}`` -- the number of translated messages
   * ``{total}`` -- the total number of translatable messages
   * ``{percent}`` -- the translated share, e.g. ``'68.75%'``

   If the template contains an unknown placeholder, Sphinx emits a warning
   and uses the default message.

.. confval:: translation_progress_ignored_documents
   :type: :code-py:`Sequence[str]`
   :default: :code-py:`()`

   A list of document names or :mod:`fnmatch` patterns, for example
   ``['index', 'changelog*']``.  Documents that match an entry do not get
   a note.
