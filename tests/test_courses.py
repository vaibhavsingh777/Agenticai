import unittest
from scripts.index_data import clean


class CourseTests(unittest.TestCase):
    def test_slide_cleanup(self):
        text = "Indian Institute of Technology Kharagpur\n\n TCP \n• Reliable delivery"
        self.assertEqual(clean(text), "TCP\n• Reliable delivery")
