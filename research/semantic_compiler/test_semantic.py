import unittest
from .semantic import parse, compare

class SemanticTests(unittest.TestCase):
    def test_inverse(self):
        self.assertEqual(compare(parse('أحمد أكبر من خالد'), parse('خالد أصغر من أحمد')), 'EQUIVALENT')
    def test_negation(self):
        self.assertEqual(compare(parse('أحمد أكبر من خالد'), parse('أحمد ليس أكبر من خالد')), 'CONTRADICTION')
    def test_reverse(self):
        self.assertEqual(compare(parse('أحمد أكبر من خالد'), parse('خالد أكبر من أحمد')), 'CONTRADICTION')
    def test_equal_possible(self):
        self.assertEqual(compare(parse('أحمد ليس أكبر من خالد'), parse('خالد ليس أكبر من أحمد')), 'UNKNOWN')
    def test_report(self):
        self.assertEqual(parse('قال محمد إن أحمد أكبر من خالد').attribution, 'محمد')
        self.assertEqual(compare(parse('قال محمد إن أحمد أكبر من خالد'), parse('أحمد أكبر من خالد')), 'UNKNOWN')
    def test_possible(self):
        self.assertEqual(parse('ربما أحمد أكبر من خالد').modality, 'possible')
        self.assertEqual(compare(parse('ربما أحمد أكبر من خالد'), parse('أحمد أكبر من خالد')), 'UNKNOWN')
    def test_unknown(self):
        self.assertIsNone(parse('نجح جميع الطلاب'))
        self.assertIsNone(parse('أحمد أكبر من خالد ولكنه لم ينجح'))
    def test_age(self):
        self.assertEqual(compare(parse('عمر أحمد يتجاوز عمر خالد'), parse('خالد أصغر من أحمد')), 'EQUIVALENT')
    def test_diacritics(self):
        self.assertEqual(compare(parse('أحمد أكبر عمرًا من خالد'), parse('خالد أصغر من أحمد')), 'EQUIVALENT')

if __name__ == '__main__': unittest.main()
