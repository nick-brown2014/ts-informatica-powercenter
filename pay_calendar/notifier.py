"""Notification seam for the pay calendar runner.

The default notifier deliberately writes to stdout. A production adapter can
implement ``Notifier.notify`` and be injected by an orchestrator; no transport
or credentials belong in this replacement.
"""

from dataclasses import dataclass
from typing import Optional, Sequence


class Notifier:
    def notify(
        self, recipients: Sequence[str], subject: str, body: str, failure: bool = False
    ) -> None:
        raise NotImplementedError


@dataclass
class StdoutNotifier(Notifier):
    def notify(
        self, recipients: Sequence[str], subject: str, body: str, failure: bool = False
    ) -> None:
        kind = "FAILURE" if failure else "SUCCESS"
        print(f"NOTIFICATION [{kind}]")
        print(f"To: {', '.join(recipients) or '(none)'}")
        print(f"Subject: {subject}")
        print(body)


def parse_recipients(value: Optional[str]) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.replace(";", ",").split(",") if item.strip()]
