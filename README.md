# magiclass

`magiclass` is a Python module that synthesizes code on demand with `llm`.

It supports two main patterns:

1. Dynamic module-level functions:

```python
import magiclass

magiclass.write_text_to_file(text="hello", filename="hello.txt")
```

2. Dynamic generated classes:

```python
import magiclass

MyPath = magiclass.MyPath
path = MyPath("/home/malcom")
new_path = path / "dev" / "project"
magiclass.write_text_to_file(text=str(new_path), filename="hello.txt")
```

## Requirements

- Python 3.11+
- `llm` available either:
  - as an importable Python package, or
  - as the `llm` CLI on `PATH`
- at least one working model configured for `llm`

`LLMBackend` will try a small fallback list of `llm` models if you do not set one explicitly.

## How It Works

- Missing module attributes become generated functions.
- Missing uppercase module attributes become generated classes.
- Generated classes synthesize `__init__`, operators, and regular methods lazily from usage.
- Generated module methods are persisted under `.magiclass/magiclass.pkl`.
- Generated class definitions are persisted there too.
- `write_script()` freezes the current caller script by default:
  - it copies the original script body
  - replaces `import magiclass` with explicit runtime code
  - embeds all currently generated module methods and generated classes

There is also a fallback export mode:

```python
magiclass.write_script("runtime_only.py", preserve_script=False)
```

That writes a standalone runtime module instead of freezing the caller script.

## Dynamic Functions

Basic usage:

```python
import magiclass

magiclass.write_text_to_file(text="hello from magiclass", filename="hello.txt")
magiclass.write_script("example_exported_magiclass.py", class_name="FrozenMagiclass")
```

## Dynamic Classes

There are two valid ways to create a generated class:

```python
import magiclass

MyPath = magiclass.MyPath
```

or:

```python
import magiclass

magiclass.MyPath = type
MyPath = magiclass.MyPath
```

Use `type`, not `type()`.
`type()` with no arguments is invalid Python and raises before `magiclass` can intercept it.

Example:

```python
import magiclass

magiclass.MyPath = type
MyPath = magiclass.MyPath

path = MyPath("/home/malcom")
new_path = path / "dev" / "project"

magiclass.write_text_to_file(text=str(new_path), filename="hello.txt")
magiclass.write_script("example_exported_magiclass.py", class_name="FrozenMagiclass")
```

Generated class instances expose values from `self.state` as attributes if the generated code stores them there.

## Persistence

By default, successful generated module calls autosave immediately.

Default location:

```text
.magiclass/magiclass.pkl
```

You can also save manually:

```python
import magiclass

magiclass.save()
```

Notes:

- module state is persisted
- generated class definitions are persisted
- arbitrary live instances of generated classes are not serialized automatically as object graphs

## Freezing a Script

If your script contains:

```python
import magiclass
```

then this:

```python
magiclass.write_script("frozen.py", class_name="FrozenMagiclass")
```

will produce a mostly unchanged copy of that script with embedded explicit Python code replacing the runtime dependency on dynamic generation.

The exported script keeps the original script body as intact as possible.
Its original `magiclass.write_script(...)` call is removed in the frozen copy so the exported script does not keep rewriting itself.

## Path-Like Fallback

Classes whose names end with `Path` have a narrow manual fallback for:

- `__init__`
- `__truediv__`
- `__str__`
- `__fspath__`

This exists so path-style examples keep working even if model output is weak or returns a plain string instead of a new path object.

## Example

See [example.py](/home/malcom/dev/magiclass/example.py).

Current example flow:

```python
import magiclass

magiclass.MyPath = type
MyPath = magiclass.MyPath
path = MyPath("/home/malcom")
new_path = path / "dev" / "project"
magiclass.write_text_to_file(text=str(new_path), filename="hello.txt")
magiclass.write_script("example_exported_magiclass.py", class_name="FrozenMagiclass")
```

## Verification

Verified locally with:

```bash
python -m unittest discover -s tests -q
python example.py
python example_exported_magiclass.py
```
