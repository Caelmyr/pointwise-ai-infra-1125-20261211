import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from relieflab.drill.service import Drill


class BenchCase(TestCase):
    def setUp(self):
        root = '/dev/shm' if os.access('/dev/shm',os.W_OK | os.X_OK) else None
        room = TemporaryDirectory(prefix='relief-unit-',dir=root)
        self.addCleanup(room.cleanup)
        self.root = Path(room.name)
        self.drill = Drill(self.root)
