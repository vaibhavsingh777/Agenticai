import unittest

from retriever.ranking import BM25, fuse, manual_chunks


class RankingTests(unittest.TestCase):
    def test_bm25_normalization_and_length(self):
        index = BM25(["ﬁrst moment of a random variable", "first moment", "variance"])
        self.assertEqual(index.rank("FIRST!"), [1, 0])
        self.assertEqual(index.rank("absent"), [])
        with self.assertRaises(ValueError):
            BM25(["", " ... "])

    def test_bm25_term_frequency_and_ties(self):
        index = BM25(["x y", "x x", "x z"])
        self.assertEqual(index.rank("x"), [1, 0, 2])

    def test_fusion_rewards_agreement(self):
        self.assertEqual(fuse([0, 2], [1, 2]), [2, 0, 1])
        self.assertEqual(fuse([2, 1], []), [2, 1])

    def test_manual_coverage_before_duplicates(self):
        pages = [1, 1, 2, 3, 4, 5]
        self.assertEqual(manual_chunks(pages, [1, 2, 3, 4, 5]), [0, 2, 3, 4])
        self.assertEqual(manual_chunks(pages, [1, 2]), [0, 2, 1])
        self.assertEqual(manual_chunks(pages, []), [])
        with self.assertRaises(ValueError):
            manual_chunks(pages, [7])
