"""The book and its external references share one set of term statistics."""

import unittest

from eb_ask_index import external_chunks, pack_chunks, tokenize


class IndexTest(unittest.TestCase):
    def test_refresh_preserves_terms_beyond_the_excerpt(self):
        chapter = {
            "source": "book",
            "origin": "this book",
            "title": "Patches",
            "text": "file " * 300 + "sourcepath",
            "url": "patches.html#strip",
        }
        reference = external_chunks([{
            "source": "easybuild-docs",
            "origin": "EasyBuild",
            "text": "The sourcepath determines the directory for the patch.",
            "url": "https://docs.easybuild.io/",
        }])
        book = pack_chunks([chapter])
        self.assertNotIn("sourcepath", book["chunks"][0]["text"])
        built = pack_chunks([chapter] + reference)
        refreshed = pack_chunks(reference, book["chunks"])
        self.assertEqual(refreshed, built)
        self.assertEqual(pack_chunks(reference, refreshed["chunks"]), built)
        self.assertEqual(pack_chunks([], refreshed["chunks"]), book)
        self.assertEqual(built["chunks"][0]["tf"]["sourcepath"], 1)
        self.assertEqual(built["chunks"][0]["tf"]["patches"], 2)
        self.assertEqual(built["chunks"][1]["origin"], "EasyBuild")

    def test_easyconfig_identifiers_are_searchable_by_word(self):
        self.assertEqual(tokenize("start_dir"), ["start_dir", "start", "dir"])
        self.assertEqual(pack_chunks([])["n"], 0)
