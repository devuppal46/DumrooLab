import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .pseudonymization import LinkageError, PatientPseudonymizer


class PseudonymizationTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "link.key"

    def test_reopening_preserves_linkage(self):
        source = str(uuid4())
        first = PatientPseudonymizer(self.path, allow_create=True)
        second = PatientPseudonymizer(self.path, allow_create=False)
        self.assertEqual(first.patient_key(source), second.patient_key(f" {source} "))
        self.assertNotEqual(first.patient_key(source), second.patient_key(str(uuid4())))
        with self.assertRaises(ValueError):
            first.patient_key(" ")

    def test_corrupt_key_is_never_replaced(self):
        self.path.write_bytes(b"truncated")
        with self.assertRaises(LinkageError):
            PatientPseudonymizer(self.path, allow_create=True)
        self.assertEqual(self.path.read_bytes(), b"truncated")
