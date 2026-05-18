import argparse
import re
from pathlib import Path

import magiclass


RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
DIM = "\033[2m"


def stylize(text: str, *codes: str) -> str:
    return "".join(codes) + text + RESET


def slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return slug or "default"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="magiclass demo")
    parser.add_argument(
        "--model",
        help="LLM model name to pass to magiclass.LLMBackend",
    )
    return parser.parse_args()


def announce(title: str) -> None:
    print(f"\n{stylize('== ' + title + ' ==', BOLD, CYAN)}")


def note(text: str) -> None:
    print(stylize(text, DIM))


def action(text: str) -> None:
    print(stylize(text, YELLOW))


def result(label: str, value: object) -> None:
    print(f"{stylize(label, BOLD, GREEN)} {value}")


def main() -> None:
    args = parse_args()
    model_label = args.model or "default model selection"
    persistence_name = f"example-{slugify(args.model)}.pkl" if args.model else "example.pkl"
    persistence_path = Path(".magiclass") / persistence_name

    magiclass.configure_default(
        backend=magiclass.LLMBackend(model_name=args.model),
        persistence_path=persistence_path,
        autosave=True,
    )

    print(stylize("This example shows module-level functions, generated classes, special methods, and script freezing.", BOLD))
    note("The first run may take longer because methods and classes are synthesized on demand.")
    note("Lowercase names are used here for generated functions. Uppercase names are reserved for generated classes.")
    note(f"Using model: {model_label}")
    note(f"Persistence file: {persistence_path}")

    announce("Generate a function on first call")
    action("Calling magiclass.print_rainbow_ansi_letters(...)")
    magiclass.print_rainbow_ansi_letters(
        text="these letters should be rainbow coloured",
        output_fn=print,
    )

    announce("Generate a function that inspects the current environment")
    current_dir = magiclass.get_current_absolute_path()
    result("magiclass.get_current_absolute_path() ->", current_dir)

    announce("Generate a class placeholder, then instantiate it")
    action("Assigning magiclass.MyPath = type so the missing class is created lazily.")
    magiclass.MyPath = type
    MyPath = magiclass.MyPath
    path = MyPath(current_dir)
    result("MyPath(current_dir) ->", path)

    announce("Generate a special method the first time it is used")
    new_path = path / "test"
    result("path / 'test' ->", new_path)

    announce("Generate a file-writing helper and use it")
    magiclass.write_text_to_file(
        text=str(new_path),
        filename="hello.txt",
        create_dirs_if_necessary=True,
    )
    result("Wrote hello.txt containing:", new_path)

    announce("Freeze this script into explicit Python")
    magiclass.write_script("example_exported_magiclass.py", class_name="FrozenMagiclass")
    result("Wrote", "example_exported_magiclass.py")
    note("Re-running this example should reuse saved generated code from .magiclass/magiclass.pkl.")


if __name__ == "__main__":
    main()
