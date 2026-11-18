import ast
from importlib.util import resolve_name
from pathlib import Path
import sys
import unittest


PACKAGE = "graph_hamiltonian"
CONTEXTS = ("analysis", "experimentation", "numerical_inference", "physical_modeling")


def imports(path, package):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            if node.module:
                yield module
            else:
                yield from (module + "." + a.name for a in node.names)


class DependencyDirectionTests(unittest.TestCase):
    def test_inner_layers_import_only_their_own_inward_dependencies(self):
        root = Path(__file__).resolve().parents[1] / "src" / PACKAGE
        for context in CONTEXTS:
            package = f"{PACKAGE}.{context}"
            for layer in ("domain", "application"):
                path = root / context / f"{layer}.py"
                for name in imports(path, package):
                    with self.subTest(path=path, imported=name):
                        if name.split(".")[0] in sys.stdlib_module_names:
                            if layer == "domain":
                                self.assertNotIn(name.split(".")[0], {
                                    "pathlib", "os", "csv", "json", "tempfile", "random",
                                    "shutil", "socket", "subprocess",
                                })
                        else:
                            allowed = [package + "." + layer]
                            if layer == "application":
                                allowed += [package + ".domain", package + ".ports"]
                            self.assertIn(name, allowed)

    def test_other_contexts_consume_only_public_apis(self):
        root = Path(__file__).resolve().parents[1] / "src" / PACKAGE
        for context in CONTEXTS:
            for path in (root / context).rglob("*.py"):
                package = ".".join([PACKAGE, *path.parent.relative_to(root).parts])
                for name in imports(path, package):
                    components = name.split(".")
                    if (len(components) >= 2 and components[0] == PACKAGE
                            and components[1] in CONTEXTS and components[1] != context):
                        with self.subTest(path=path, imported=name):
                            self.assertEqual(len(components), 2)
