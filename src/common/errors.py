"""The two ways a problem is reported: an error that stops the command, and a finding."""

from __future__ import annotations

from dataclasses import dataclass

ERROR = "error"
WARNING = "warning"


class ClioError(Exception):
    """The input cannot be used. The command stops and writes nothing."""

    def __init__(self, where: str, message: str) -> None:
        super().__init__(f"{where}: {message}")
        self.where = where
        self.message = message


@dataclass(frozen=True)
class Finding:
    """One problem that does not stop the others from being looked at."""

    severity: str  # ERROR / WARNING
    code: str
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.severity}: {self.where}: {self.message} [{self.code}]"


def error(code: str, where: str, message: str) -> Finding:
    return Finding(ERROR, code, where, message)


def warning(code: str, where: str, message: str) -> Finding:
    return Finding(WARNING, code, where, message)


def has_errors(findings: list[Finding]) -> bool:
    return any(finding.severity == ERROR for finding in findings)
