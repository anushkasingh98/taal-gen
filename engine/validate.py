from engine.types import Grid, Issue


def validate_grid(grid: Grid, start_matra: int,
                  tihai_landing: tuple[int, int] | None = None) -> tuple[Issue, ...]:
    """Check supplied positions. A caller may identify the ending cell of a tihai."""
    issues: list[Issue] = []
    if not 1 <= start_matra <= grid.tal.matras:
        issues.append(Issue("Declared start is outside the tal"))
    if not grid.cells or grid.cells[0].matra != start_matra:
        issues.append(Issue("First cell must match the declared start"))
    previous = (0, 0)
    for cell in grid.cells:
        position = (cell.avartan, cell.matra)
        if cell.avartan < 1 or not 1 <= cell.matra <= grid.tal.matras:
            issues.append(Issue("Cell is outside the tal", *position))
        if position <= previous:
            issues.append(Issue("Cell positions must increase", *position))
        previous = position
    if tihai_landing is not None:
        if not any((c.avartan, c.matra) == tihai_landing and c.bols for c in grid.cells):
            issues.append(Issue("Marked landing has no bol", *tihai_landing))
        if tihai_landing[1] != 1:
            issues.append(Issue("Marked tihai does not land on sam", *tihai_landing))
    return tuple(issues)
