from __future__ import annotations

from dataclasses import dataclass, field

__NAMESPACE__ = "http://hello/"


@dataclass(kw_only=True)
class HelloByeError:
    class Meta:
        namespace = "http://hello/"

    message: str | None = field(
        default=None,
        metadata={
            "type": "Element",
            "namespace": "",
        },
    )


@dataclass(kw_only=True)
class HelloError:
    class Meta:
        namespace = "http://hello/"

    message: str | None = field(
        default=None,
        metadata={
            "type": "Element",
            "namespace": "",
        },
    )
