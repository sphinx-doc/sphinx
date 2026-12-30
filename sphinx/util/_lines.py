from __future__ import annotations


def parse_line_num_spec(spec: str, total: int) -> list[int]:
    """Parse a line number spec (such as "1,2,4-6") and return a list of
    wanted line numbers.
    """
    items = []
    parts = spec.split(',')
    for part in parts:
        try:
            begend = part.strip().split('-')
            if begend == ['', '']:
                raise ValueError  # ruff: ignore[raise-within-try]
            if len(begend) == 1:
                line_num = int(begend[0])
                if line_num < 1:
                    raise ValueError  # ruff: ignore[raise-within-try]
                items.append(line_num - 1)
            elif len(begend) == 2:
                start = int(begend[0] or 1)  # left half open (cf. -10)
                end = int(begend[1] or max(start, total))  # right half open (cf. 10-)
                if start < 1 or start > end:  # invalid range (cf. 0-3, 10-1)
                    raise ValueError  # ruff: ignore[raise-within-try]
                items.extend(range(start - 1, end))
            else:
                raise ValueError  # ruff: ignore[raise-within-try]
        except ValueError as exc:
            msg = f'invalid line number spec: {spec!r}'
            raise ValueError(msg) from exc

    return items
