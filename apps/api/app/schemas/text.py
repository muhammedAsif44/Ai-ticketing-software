"""Text rules shared by the schemas."""

from pydantic import AfterValidator


def _one_line(value: str) -> str:
    # splitlines() knows every kind of line break, not only \n.
    if "".join(value.splitlines()) != value:
        raise ValueError("must be on one line.")
    return value


# For titles and names: they end up in email headers, which are one line.
OneLine = AfterValidator(_one_line)
