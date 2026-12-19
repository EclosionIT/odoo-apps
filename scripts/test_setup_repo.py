"""Pruebas de scripts/setup-repo.sh en simulación, con un `gh` falso que no llama a GitHub.

python3 -m unittest discover -s scripts -p 'test_*.py'
"""

import json
import os
import stat
import subprocess
import tempfile
import textwrap
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "setup-repo.sh")

# gh falso: responde lo justo a las lecturas del script desde variables FAKE_* y anota cada llamada
# en FAKE_LOG. Cualquier escritura (--method) también se anota, para comprobar que la simulación no
# escribe nada.
FAKE_GH = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import os, sys
    args = sys.argv[1:]
    with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
        log.write(" ".join(args) + "\\n")
    if args[:2] == ["config", "get"]:
        print("https")
    elif args[:1] == ["repo"]:
        print(os.environ["FAKE_REPO"])
    elif "--method" in args:
        pass
    elif args[0] == "api":
        path = next(a for a in args[1:] if not a.startswith("-") and "/" in a)
        if path.endswith("/rulesets"):
            print(os.environ.get("FAKE_RULESET_ID", ""))
        elif path.endswith("/branches"):
            print("\\n".join(os.environ["FAKE_BRANCHES"].split(",")))
        elif "/contents/" in path:
            ref = path.split("ref=")[1]
            sys.exit(0 if ref in os.environ.get("FAKE_EJEMPLO", "").split(",") else 1)
        else:
            print(os.environ["FAKE_DEFAULT"])
    """
)


class TestSetupRepo(unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        bindir = os.path.join(self.tmp.name, "bin")
        os.mkdir(bindir)
        gh = os.path.join(bindir, "gh")
        with open(gh, "w", encoding="utf-8") as handle:
            handle.write(FAKE_GH)
        os.chmod(gh, os.stat(gh).st_mode | stat.S_IEXEC)
        self.log = os.path.join(self.tmp.name, "gh.log")
        self.env = dict(
            os.environ,
            PATH=bindir + os.pathsep + os.environ["PATH"],
            FAKE_LOG=self.log,
            FAKE_REPO="EclosionIT/nuevo",
            FAKE_BRANCHES="19.0,20.0,main",
            FAKE_DEFAULT="main",
            FAKE_EJEMPLO="19.0,20.0",
        )

    def run_script(self, *args, **env):
        result = subprocess.run(
            ["bash", SCRIPT, *args],
            cwd=self.tmp.name,
            env=dict(self.env, **env),
            capture_output=True,
            text=True,
            check=False,
        )
        writes = []
        if os.path.exists(self.log):
            with open(self.log, encoding="utf-8") as handle:
                writes = [line for line in handle if "--method" in line]
        self.assertEqual(writes, [], "la simulación no debe escribir en GitHub")
        return result

    def ruleset(self, output):
        start = output.index('{\n    "name"')
        return json.JSONDecoder().raw_decode(output[start:])[0]

    def test_simulacion_repo_con_main(self):
        result = self.run_script("--repo", "EclosionIT/nuevo", "--sin-ejemplo")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = result.stdout
        self.assertIn("19.0: ya existe.", out)
        self.assertIn("20.0: ya existe.", out)
        self.assertIn("default_branch=20.0", out)
        self.assertIn("--method DELETE repos/EclosionIT/nuevo/git/refs/heads/main", out)
        # Un commit por rama al quitar el ejemplo.
        self.assertEqual(out.count("git -C"), 8, out)
        self.assertIn("HEAD:refs/heads/19.0", out)
        self.assertIn("HEAD:refs/heads/20.0", out)
        ruleset = self.ruleset(out)
        self.assertEqual(
            ruleset["conditions"]["ref_name"]["include"],
            ["refs/heads/19.0", "refs/heads/20.0"],
        )
        self.assertEqual(
            ruleset["bypass_actors"],
            [
                {
                    "actor_id": 5,
                    "actor_type": "RepositoryRole",
                    "bypass_mode": "pull_request",
                }
            ],
        )
        rules = {rule["type"]: rule.get("parameters") for rule in ruleset["rules"]}
        self.assertIn("deletion", rules)
        self.assertIn("non_fast_forward", rules)
        self.assertEqual(rules["pull_request"]["required_approving_review_count"], 1)
        self.assertTrue(rules["pull_request"]["dismiss_stale_reviews_on_push"])
        self.assertEqual(
            rules["required_status_checks"]["required_status_checks"],
            [{"context": "ci / result", "integration_id": 15368}],
        )
        self.assertIn("--method POST repos/EclosionIT/nuevo/rulesets", out)

    def test_simulacion_ya_configurado(self):
        result = self.run_script(
            "--repo",
            "EclosionIT/nuevo",
            FAKE_BRANCHES="19.0,20.0",
            FAKE_DEFAULT="20.0",
            FAKE_RULESET_ID="42",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        out = result.stdout
        self.assertIn("Ya es 20.0.", out)
        self.assertNotIn("refs/heads/main", out)
        self.assertNotIn("git -C", out)
        self.assertIn("--method PUT repos/EclosionIT/nuevo/rulesets/42", out)

    def test_falta_una_serie_se_crea_desde_la_plantilla(self):
        result = self.run_script(
            "--repo", "EclosionIT/nuevo", "--sin-ejemplo", FAKE_BRANCHES="20.0"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        out = result.stdout
        self.assertIn("19.0: falta", out)
        self.assertIn(
            "https://github.com/EclosionIT/odoo-addons-template.git "
            "refs/heads/19.0:refs/heads/19.0",
            out,
        )
        self.assertIn("push --quiet origin refs/heads/19.0:refs/heads/19.0", out)
        self.assertIn("HEAD:refs/heads/19.0", out)

    def test_sin_ejemplo_no_toca_ramas_sin_el_modulo(self):
        result = self.run_script(
            "--repo", "EclosionIT/nuevo", "--sin-ejemplo", FAKE_EJEMPLO="20.0"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("19.0: no tiene eclo_modulo_ejemplo/.", result.stdout)
        self.assertNotIn("HEAD:refs/heads/19.0", result.stdout)
        self.assertIn("HEAD:refs/heads/20.0", result.stdout)

    def test_rechaza_series_y_la_plantilla(self):
        result = self.run_script("--series", "20.0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--series ya no existe", result.stderr)
        result = self.run_script(FAKE_REPO="EclosionIT/odoo-addons-template")
        self.assertEqual(result.returncode, 1)
        self.assertIn("es la plantilla", result.stderr)


if __name__ == "__main__":
    unittest.main()
