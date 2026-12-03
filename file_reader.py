"""Fuentes de nombres de archivo. La aplicación no abre el contenido de los PDF."""

import codecs
import io
import stat
from pathlib import Path


def read_pasted(text):
    yield from _nonempty_lines(io.StringIO(text, newline=None))


def _nonempty_lines(stream):
    for index, raw in enumerate(stream, 1):
        line = raw.rstrip("\r\n")
        if line.strip():
            yield index, line


def read_folder(folder):
    paths = sorted(
        (path for path in Path(folder).iterdir()
         if path.suffix.lower() == ".pdf" and stat.S_ISREG(path.stat().st_mode)),
        key=lambda path: (path.name.casefold(), path.name),
    )
    for index, path in enumerate(paths, 1):
        yield index, path.name


def read_txt(path):
    with open(path, "rb") as source:
        prefix = source.read(4)
        encodings = (
            ("utf-32",) if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE))
            else ("utf-16",) if prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
            else ("utf-8-sig", "cp1252") if not prefix.startswith(codecs.BOM_UTF8)
            else ("utf-8-sig",)
        )

    # Se comprueba la codificación completa antes de entregar una sola línea.
    for encoding in encodings:
        try:
            with open(path, encoding=encoding) as source:
                while source.read(64 * 1024):
                    pass
        except UnicodeDecodeError:
            continue
        with open(path, encoding=encoding) as source:
            yield from _nonempty_lines(source)
        return
    raise ValueError("No se pudo leer el TXT. Guárdalo como UTF-8 e inténtalo de nuevo.")
