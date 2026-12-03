"""Análisis independiente de la interfaz y del sistema de archivos."""

import re
from collections import Counter
from dataclasses import dataclass

# Algunas exportaciones agregan «pdf» al número sin el punto inicial.
_PATTERN = re.compile(
    r"[0-9]{3}-[0-9]{3}(?:\s*-\s*|\s+)([0-9]+)(?:\s*pdf)?(?:\s*\..*)?",
    re.IGNORECASE,
)


def validate_filename(value):
    """Valida el nombre base y devuelve la parte correspondiente a la factura."""
    path = value.strip()
    if len(path) >= 2 and path[0] in "\"'" and path[-1] == path[0]:
        path = path[1:-1].strip()
    name = re.split(r"[/\\]", path)[-1].strip()
    match = _PATTERN.fullmatch(name)
    if not match:
        raise ValueError("Se esperaba una serie y un número, como 001-001 3178 o 001-001-3178.")
    return match[1]


def extract_invoice(value):
    return int(validate_filename(value))


def find_duplicates(counts):
    return {number: count for number, count in sorted(counts.items()) if count > 1}


def find_outside(numbers, start, end):
    return tuple(sorted(number for number in numbers if not start <= number <= end))


def calculate_missing(numbers, start, end):
    """Representa la diferencia del rango y el conjunto en intervalos compactos."""
    cursor = start
    for number in sorted(number for number in numbers if start <= number <= end):
        if cursor < number:
            yield range(cursor, number)
        cursor = number + 1
    if cursor <= end:
        yield range(cursor, end + 1)


@dataclass
class Analysis:
    start: int | None
    end: int | None
    counts: Counter
    gaps: tuple
    duplicates: dict
    outside: tuple
    invalid: list

    @property
    def expected(self):
        return 0 if self.start is None or self.end is None else self.end - self.start + 1

    @property
    def found(self):
        return len(self.counts) - len(self.outside)

    @property
    def missing_count(self):
        return self.expected - self.found if self.counts else 0

    def missing_numbers(self, offset=0, limit=None):
        """Itera en orden y permite saltar páginas sin expandir los intervalos."""
        for gap in self.gaps:
            size = gap.stop - gap.start
            if offset >= size:
                offset -= size
                continue
            stop = gap.stop if limit is None else min(gap.stop, gap.start + offset + limit)
            yield from range(gap.start + offset, stop)
            if limit is not None:
                limit -= stop - gap.start - offset
                if limit == 0:
                    return
            offset = 0


def analyze(lines, start=None, end=None):
    if start is not None and end is not None and start > end:
        raise ValueError("El número inicial debe ser menor o igual que el final.")

    counts = Counter()
    invalid = []
    for line_number, line in lines:
        try:
            number = extract_invoice(line)
        except ValueError as exc:
            invalid.append((line_number, line, str(exc)))
        else:
            counts[number] += 1

    if not counts:
        return Analysis(start, end, counts, (), {}, (), invalid)

    numbers = set(counts)
    start = min(numbers) if start is None else start
    end = max(numbers) if end is None else end
    if start > end:
        raise ValueError("El límite indicado queda fuera del rango deducido. Indica ambos límites.")
    return Analysis(
        start, end, counts, tuple(calculate_missing(numbers, start, end)),
        find_duplicates(counts), find_outside(numbers, start, end), invalid,
    )
