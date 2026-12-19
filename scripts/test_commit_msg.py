"""Pruebas de scripts/commit_msg.py: python3 -m unittest discover -s scripts -p 'test_*.py'"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commit_msg  # noqa: E402


class TestCommitMsg(unittest.TestCase):
    def check(self, message):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(message)
        try:
            return commit_msg.main(["commit_msg.py", handle.name])
        finally:
            os.unlink(handle.name)

    def test_validos(self):
        for message in (
            "feat(eclo_modulo_ejemplo): registro de ejemplo\n\nCuerpo.\n",
            "fix: corrige el cálculo\n",
            "refactor(eclo_nomina)!: cambia la API\n",
            "# comentario de git\n\nchore: ordena\n",
            'Revert "fix(eclo_nomina): algo"\n',
            "Merge 19.0 into 20.0\n",
            "Merge branch '19.0' into 20.0\n",
            "Merge branch 'feat/x' into fix/y\n",
            "fixup! feat: algo\n",
        ):
            with self.subTest(message=message):
                self.assertEqual(self.check(message), 0)

    def test_invalidos(self):
        for message in (
            "arreglo cosas\n",
            "Feat: mayúscula\n",
            "feat:sin espacio\n",
            "feat(): alcance vacío\n",
            'Revert "arreglo cosas"\n',
            "# solo comentarios\n",
            "",
        ):
            with self.subTest(message=message):
                self.assertEqual(self.check(message), 1)


if __name__ == "__main__":
    unittest.main()
