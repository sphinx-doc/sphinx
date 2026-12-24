:mod:`sphinx.ext.translation_progress` -- Translation progress notices
======================================================================

Enable the extension in :file:`conf.py` to show a note on documents
that contain untranslated text.

.. code-block:: python

   extensions = ['sphinx.ext.translation_progress']

The note reports the percentage of translated elements in each document.
Documents with no translatable elements or with all elements translated
do not receive a note.
