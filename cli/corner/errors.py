"""Errors meant for a person to read: one plain line per problem."""


class CornerError(Exception):
    """One or more problems found; `problems` holds one line each."""

    def __init__(self, problems):
        if isinstance(problems, str):
            problems = [problems]
        self.problems = list(problems)
        super().__init__("\n".join(self.problems))


class Problems:
    """Collects problems so a check reports all of them at once, not the first."""

    def __init__(self):
        self.items = []

    def add(self, where, message):
        self.items.append(f"{where}: {message}")

    def raise_if_any(self):
        if self.items:
            raise CornerError(self.items)

    def __bool__(self):
        return bool(self.items)
