"""Text rules shared by the schemas."""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints


def _one_line(value: str) -> str:
    # splitlines() knows every kind of line break, not only \n.
    if "".join(value.splitlines()) != value:
        raise ValueError("must be on one line.")
    return value


# For titles and names: they end up in email headers, which are one line.
OneLine = AfterValidator(_one_line)

# A person's, team's or list entry's name.
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    OneLine,
]
