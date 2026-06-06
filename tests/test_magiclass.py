from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import magiclass
from magiclass import GenerationRequest, Magiclass


class FakeBackend:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def generate_method(self, request: GenerationRequest) -> str:
        self.calls.append(request.method_name)
        name = request.method_name
        class_name = request.class_name

        if class_name.endswith("Path") and name == "__init__":
            return """
def __init__(self, *args, **kwargs):
    raw = args[0] if args else kwargs.get("path") or kwargs.get("value") or ""
    text = str(raw)
    self.state["parts"] = [part for part in text.split("/") if part]
    self.state["is_absolute"] = text.startswith("/")
"""

        if class_name.endswith("Path") and name == "__truediv__":
            return """
def __truediv__(self, *args, **kwargs):
    segment = str(args[0]).strip("/")
    child = type(self)()
    child.state["parts"] = list(self.state.get("parts", []))
    child.state["is_absolute"] = self.state.get("is_absolute", False)
    if segment:
        child.state["parts"].append(segment)
    return child
"""

        if class_name.endswith("Path") and name == "__str__":
            return """
def __str__(self, *args, **kwargs):
    prefix = "/" if self.state.get("is_absolute") else ""
    return prefix + "/".join(self.state.get("parts", []))
"""

        if name == "reverse_text":
            return """
def reverse_text(self, *args, **kwargs):
    return args[0][::-1]
"""

        if name == "describe":
            positional_types = request.signature_key[1]
            if positional_types == ("builtins.str",):
                return """
def describe(self, *args, **kwargs):
    return f"string:{args[0]}"
"""
            if positional_types == ("builtins.int",):
                return """
def describe(self, *args, **kwargs):
    return f"int:{args[0]}"
"""
            raise KeyError(request.signature_key)

        if name == "remember":
            return """
def remember(self, *args, **kwargs):
    self.state[args[0]] = args[1]
    return args[1]
"""

        if name == "recall":
            return """
def recall(self, *args, **kwargs):
    return self.state[args[0]]
"""

        if name == "__getitem__":
            return """
def __getitem__(self, *args, **kwargs):
    return self.state[args[0]]
"""

        if name == "__setitem__":
            return """
def __setitem__(self, *args, **kwargs):
    self.state[args[0]] = args[1]
"""

        if name == "__contains__":
            return """
def __contains__(self, *args, **kwargs):
    return args[0] in self.state
"""

        if name == "__len__":
            return """
def __len__(self, *args, **kwargs):
    return len(self.state)
"""

        if name == "__iter__":
            return """
def __iter__(self, *args, **kwargs):
    return iter(sorted(self.state.items()))
"""

        if name == "__call__":
            return """
def __call__(self, *args, **kwargs):
    return sum(args) + sum(kwargs.values())
"""

        if name == "__add__":
            return """
def __add__(self, *args, **kwargs):
    return self.state.get("base", 0) + args[0]
"""

        if name == "__bool__":
            return """
def __bool__(self, *args, **kwargs):
    return bool(self.state)
"""

        if name == "__enter__":
            return """
def __enter__(self, *args, **kwargs):
    self.state["entered"] = True
    return self
"""

        if name == "__exit__":
            return """
def __exit__(self, *args, **kwargs):
    self.state["exited"] = True
    return False
"""

        if name == "__fspath__":
            return """
def __fspath__(self, *args, **kwargs):
    return self.state["path"]
"""

        if name == "__round__":
            return """
def __round__(self, *args, **kwargs):
    digits = args[0] if args else None
    return round(self.state["number"], digits) if digits is not None else round(self.state["number"])
"""

        if name == "write_text_to_file":
            return """
def write_text_to_file(self, *args, **kwargs):
    text = kwargs.get("text", args[0] if args else "")
    filename = kwargs.get("filename", args[1] if len(args) > 1 else "output.txt")
    with open(filename, "w", encoding="utf-8") as handle:
        handle.write(str(text))
    return filename
"""

        raise KeyError(name)


class FailIfCalledBackend:
    def generate_method(self, request: GenerationRequest) -> str:
        raise AssertionError(f"Unexpected regeneration for {request.method_name}")


class CallSiteCapturingBackend:
    def __init__(self) -> None:
        self.requests: list[GenerationRequest] = []

    def generate_method(self, request: GenerationRequest) -> str:
        self.requests.append(request)

        if request.method_name == "__sub__":
            return """
def __sub__(self, *args, **kwargs):
    return args[0]
"""

        if request.method_name == "__contains__":
            return """
def __contains__(self, *args, **kwargs):
    return True
"""

        if request.method_name == "__matmul__":
            return """
def __matmul__(self, *args, **kwargs):
    return args[0]
"""

        if request.method_name == "__rshift__":
            return """
def __rshift__(self, *args, **kwargs):
    return args[0]
"""

        raise KeyError(request.method_name)


class MagiclassTests(unittest.TestCase):
    def make_instance(
        self,
        *,
        backend=None,
        autosave: bool = False,
        initial_state=None,
        filename: str = "magiclass.pkl",
    ) -> Magiclass:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Magiclass(
            backend=backend or FakeBackend(),
            persistence_path=Path(directory.name) / filename,
            autosave=autosave,
            initial_state=initial_state,
        )

    def test_dynamic_regular_method_is_cached_by_signature(self) -> None:
        backend = FakeBackend()
        instance = self.make_instance(backend=backend)

        self.assertEqual(instance.reverse_text("stressed"), "desserts")
        self.assertEqual(instance.reverse_text("drawer"), "reward")
        self.assertEqual(backend.calls.count("reverse_text"), 1)

    def test_container_and_call_protocols_route_through_generated_dunders(self) -> None:
        instance = self.make_instance()

        instance["alpha"] = 1
        instance["beta"] = 2

        self.assertEqual(instance["alpha"], 1)
        self.assertIn("beta", instance)
        self.assertEqual(len(instance), 2)
        self.assertEqual(list(instance), [("alpha", 1), ("beta", 2)])
        self.assertEqual(instance(3, 4, bonus=5), 12)

    def test_numeric_and_conversion_protocols_are_supported(self) -> None:
        instance = self.make_instance(
            initial_state={"base": 10, "path": "/tmp/demo.txt", "number": 4.444},
        )

        self.assertEqual(instance + 5, 15)
        self.assertTrue(instance)
        self.assertEqual(round(instance, 2), 4.44)
        self.assertEqual(os.fspath(instance), "/tmp/demo.txt")

    def test_context_manager_protocol_is_supported(self) -> None:
        instance = self.make_instance()

        with instance as entered:
            self.assertIs(entered, instance)
            self.assertTrue(instance.state["entered"])

        self.assertTrue(instance.state["exited"])

    def test_generated_methods_and_state_persist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            persistence_path = Path(directory) / "magiclass.pkl"
            writer = Magiclass(backend=FakeBackend(), persistence_path=persistence_path)

            writer.remember("token", "abc123")
            writer.recall("token")
            writer.save()

            reader = Magiclass(
                backend=FailIfCalledBackend(),
                persistence_path=persistence_path,
                autosave=False,
            )

            self.assertEqual(reader.recall("token"), "abc123")

    def test_autosave_persists_immediately_after_successful_call(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            persistence_path = Path(directory) / "autosave-now.pkl"
            writer = Magiclass(backend=FakeBackend(), persistence_path=persistence_path, autosave=True)

            writer.remember("token", "saved-now")
            writer.recall("token")

            self.assertTrue(persistence_path.exists())

            reader = Magiclass(
                backend=FailIfCalledBackend(),
                persistence_path=persistence_path,
                autosave=False,
            )
            self.assertEqual(reader.recall("token"), "saved-now")

    def test_default_persistence_path_is_hidden_under_cwd(self) -> None:
        instance = Magiclass(backend=FakeBackend(), autosave=False)
        expected_name = ".magiclass/magiclass.pkl"
        self.assertTrue(str(instance._persistence_path).endswith(expected_name))

    def test_autosave_persists_on_process_exit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            persistence_path = Path(directory) / "autosave.pkl"
            script = textwrap.dedent(
                f"""\
from magiclass import Magiclass

class Backend:
    def generate_method(self, request):
        if request.method_name == "remember":
            return '''
def remember(self, *args, **kwargs):
    self.state[args[0]] = args[1]
    return args[1]
'''
        raise KeyError(request.method_name)

instance = Magiclass(
    backend=Backend(),
    persistence_path={str(persistence_path)!r},
    autosave=True,
)
instance.remember("token", "persisted")
"""
            )

            completed = subprocess.run(
                [sys.executable, "-c", script],
                cwd="/home/malcom/dev/magiclass",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue(persistence_path.exists())

    def test_module_level_dispatch_supports_bare_import_usage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            magiclass.configure_default(
                backend=FakeBackend(),
                persistence_path=Path(directory) / "module.pkl",
                autosave=False,
            )

            self.assertEqual(magiclass.reverse_text("stressed"), "desserts")
            magiclass.remember("token", "module-level")
            self.assertEqual(magiclass.recall("token"), "module-level")

    def test_module_level_class_generation_supports_path_style_objects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            magiclass.configure_default(
                backend=FakeBackend(),
                persistence_path=Path(directory) / "classes.pkl",
                autosave=False,
            )

            magiclass.MyPath = type
            MyPath = magiclass.MyPath
            path = MyPath("/home/malcom")
            new_path = path / "dev" / "project"

            self.assertEqual(path.parts, ["home", "malcom"])
            self.assertEqual(str(new_path), "/home/malcom/dev/project")

    def test_dunder_requests_capture_operator_source_and_comment_hints(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            backend = CallSiteCapturingBackend()
            magiclass.configure_default(
                backend=backend,
                persistence_path=Path(directory) / "dunder-context.pkl",
                autosave=False,
            )

            magiclass.ImgCtx = type
            ImgCtx = magiclass.ImgCtx
            img1 = ImgCtx()
            img2 = ImgCtx()
            img3 = ImgCtx()

            # subtract pixel values of img1 from img2 and return the result
            difference = img2 - img1

            # if img1 contains a 2d area of pixels matching img3
            contains = img3 in img1

            brightened = img1 @ 1.2  # (1.2*r, 1.2*g, 1.2*b) for every pixel

            # (5.0*r, 1.0*g, 1.0*b)
            reddened = img1 @ (5.0, 1.0, 1.0)

            shifted = img1 >> 10  # shift all pixels to the right by 10

            self.assertIs(difference, img1)
            self.assertTrue(contains)
            self.assertEqual(brightened, 1.2)
            self.assertEqual(reddened, (5.0, 1.0, 1.0))
            self.assertEqual(shifted, 10)

            requests_by_name = {request.method_name: request for request in backend.requests}
            float_matmul_request = next(
                request
                for request in backend.requests
                if request.method_name == "__matmul__"
                and request.signature_key[1] == ("builtins.float",)
            )
            tuple_matmul_request = next(
                request
                for request in backend.requests
                if request.method_name == "__matmul__"
                and request.signature_key[1] == ("builtins.tuple",)
            )

            sub_request = requests_by_name["__sub__"]
            self.assertEqual(sub_request.receiver_expression, "img2")
            self.assertEqual(sub_request.expression_source, "img2 - img1")
            self.assertIn("difference = img2 - img1", sub_request.statement_source or "")
            self.assertIn(
                "subtract pixel values of img1 from img2 and return the result",
                sub_request.comment_hints,
            )
            self.assertEqual(sub_request.positional[0].caller_name, "img1")

            contains_request = requests_by_name["__contains__"]
            self.assertEqual(contains_request.receiver_expression, "img1")
            self.assertEqual(contains_request.expression_source, "img3 in img1")
            self.assertEqual(contains_request.positional[0].caller_name, "img3")
            self.assertIn(
                "if img1 contains a 2d area of pixels matching img3",
                contains_request.comment_hints,
            )

            self.assertEqual(float_matmul_request.receiver_expression, "img1")
            self.assertEqual(float_matmul_request.expression_source, "img1 @ 1.2")
            self.assertEqual(float_matmul_request.positional[0].caller_name, "1.2")
            self.assertIn(
                "(1.2*r, 1.2*g, 1.2*b) for every pixel",
                float_matmul_request.comment_hints,
            )
            self.assertIn("Observed use-site context:", float_matmul_request.build_prompt())

            self.assertEqual(tuple_matmul_request.receiver_expression, "img1")
            self.assertEqual(tuple_matmul_request.expression_source, "img1 @ (5.0, 1.0, 1.0)")
            self.assertIn("5.0", tuple_matmul_request.positional[0].caller_name)
            self.assertIn("(5.0*r, 1.0*g, 1.0*b)", tuple_matmul_request.comment_hints)

            rshift_request = requests_by_name["__rshift__"]
            self.assertEqual(rshift_request.receiver_expression, "img1")
            self.assertEqual(rshift_request.expression_source, "img1 >> 10")
            self.assertEqual(rshift_request.positional[0].caller_name, "10")
            self.assertIn(
                "shift all pixels to the right by 10",
                rshift_request.comment_hints,
            )

    def test_write_script_can_export_runtime_module_as_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            export_path = Path(directory) / "exported_magiclass.py"
            instance = Magiclass(
                backend=FakeBackend(),
                persistence_path=Path(directory) / "writer.pkl",
                autosave=False,
            )

            instance.remember("token", "exported")
            instance.recall("token")
            instance.reverse_text("stressed")
            instance.describe("alpha")
            instance.describe(7)
            instance.write_script(
                export_path,
                class_name="StaticMagiclass",
                preserve_script=False,
            )

            spec = importlib.util.spec_from_file_location("exported_magiclass", export_path)
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            self.assertEqual(module.reverse_text("stressed"), "desserts")
            self.assertEqual(module.recall("token"), "exported")
            self.assertEqual(module.describe("alpha"), "string:alpha")
            self.assertEqual(module.describe(7), "int:7")

    def test_write_script_freezes_original_script_with_generated_class(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            directory_path = Path(directory)
            source_path = directory_path / "source_script.py"
            export_path = directory_path / "frozen_script.py"
            result_path = directory_path / "result.txt"
            copied_path = directory_path / "copied_again.py"
            persistence_path = directory_path / "freeze.pkl"

            source_path.write_text(
                textwrap.dedent(
                    f"""\
                    import magiclass

                    def main() -> None:
                        magiclass.MyPath = type
                        MyPath = magiclass.MyPath
                        path = MyPath("/home/malcom")
                        new_path = path / "dev" / "project"
                        magiclass.write_text_to_file(text=str(new_path), filename={str(result_path)!r})
                        magiclass.write_script({str(copied_path)!r}, class_name="FrozenMagiclass")

                    if __name__ == "__main__":
                        main()
                    """
                ),
                encoding="utf-8",
            )

            magiclass.configure_default(
                backend=FakeBackend(),
                persistence_path=persistence_path,
                autosave=False,
            )

            magiclass.MyPath = type
            MyPath = magiclass.MyPath
            path = MyPath("/home/malcom")
            new_path = path / "dev" / "project"
            magiclass.write_text_to_file(text=str(new_path), filename=str(result_path))
            magiclass.write_script(export_path, source_path=source_path, class_name="FrozenMagiclass")

            exported_text = export_path.read_text(encoding="utf-8")
            self.assertIn("magiclass.MyPath = type", exported_text)
            self.assertIn("MyPath = magiclass.MyPath", exported_text)
            self.assertIn("class MyPath:", exported_text)
            self.assertIn("class FrozenMagiclass:", exported_text)
            self.assertNotIn("magiclass.write_script(", exported_text)
            self.assertIn("# write_script(...) removed in frozen export", exported_text)

            completed = subprocess.run(
                [sys.executable, str(export_path)],
                cwd=directory,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(result_path.read_text(encoding="utf-8"), "/home/malcom/dev/project")
            self.assertFalse(copied_path.exists())


if __name__ == "__main__":
    unittest.main()
