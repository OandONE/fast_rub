"""Keep public documentation and package metadata aligned with the code."""

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DocsMetadataConsistencyTests(unittest.TestCase):
    def test_client_constructor_docs_match_real_parameters(self):
        source = (ROOT / "fast_rub/core/client/client.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        client = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "Client"
        )
        constructor = next(
            node for node in client.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        actual = {
            arg.arg
            for arg in (
                constructor.args.posonlyargs
                + constructor.args.args
                + constructor.args.kwonlyargs
            )
            if arg.arg != "self"
        }

        docs = json.loads((ROOT / "docs/methods.json").read_text(encoding="utf-8"))
        init_docs = next(item for item in docs if item.get("id") == "init")
        documented = {row[0] for row in init_docs["params"]}
        self.assertEqual(documented, actual)

        network_limits = next(row for row in init_docs["params"] if row[0] == "network_limits")
        self.assertEqual(network_limits[1], "httpx2.Limits | None = None")

    def test_pyrubi_constructor_docs_match_real_parameters(self):
        source = (ROOT / "fast_rub/pyrubi/client/client.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        client = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "Client"
        )
        constructor = next(
            node for node in client.body
            if isinstance(node, ast.FunctionDef) and node.name == "__init__"
        )
        actual = {
            arg.arg
            for arg in (
                constructor.args.posonlyargs
                + constructor.args.args
                + constructor.args.kwonlyargs
            )
            if arg.arg != "self"
        }

        docs = json.loads((ROOT / "docs/pyrubi.json").read_text(encoding="utf-8"))
        pyrubi_docs = next(item for item in docs if item.get("id") == "PyrubiClient")
        documented = set()
        for row in pyrubi_docs["init_params"]:
            documented.update(name.strip() for name in row[0].split("/"))
        self.assertEqual(documented, actual)

    def test_cli_docs_do_not_pin_an_obsolete_version(self):
        docs = json.loads((ROOT / "docs/features.json").read_text(encoding="utf-8"))
        cli = next(item for item in docs if item.get("id") == "CLI")
        self.assertNotIn("6.11.2", cli["example"])
        self.assertIn("<installed-version>", cli["example"])

    def test_python_ci_matrix_versions_have_package_classifiers(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        matrix_match = re.search(r'python-version:\s*\[([^\]]+)\]', workflow)
        self.assertIsNotNone(matrix_match)
        matrix_versions = set(re.findall(r'"(3\.\d+)"', matrix_match.group(1)))
        classifiers = set(re.findall(r'Programming Language :: Python :: (3\.\d+)', pyproject))
        self.assertTrue(matrix_versions)
        self.assertLessEqual(matrix_versions, classifiers)


if __name__ == "__main__":
    unittest.main()
