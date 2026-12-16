"""Version and build metadata.

The version comes from the package. Build number, commit and build date are
injected at image build time (see ``Dockerfile``) through environment
variables, so a running server can always say exactly which build it is.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass

from repatdesk import __version__


@dataclass(frozen=True)
class BuildInfo:
    version: str
    build_number: str
    commit: str
    build_date: str

    @property
    def short_commit(self) -> str:
        return self.commit[:7] if self.commit else ""

    @property
    def label(self) -> str:
        """Human label such as ``1.0.0 (build 42, 1a2b3c4)``."""
        parts = []
        if self.build_number:
            parts.append(f"build {self.build_number}")
        if self.short_commit:
            parts.append(self.short_commit)
        return f"{self.version} ({', '.join(parts)})" if parts else self.version

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


def get_build_info() -> BuildInfo:
    return BuildInfo(
        version=__version__,
        build_number=os.environ.get("REPATDESK_BUILD_NUMBER", "").strip(),
        commit=os.environ.get("REPATDESK_GIT_SHA", "").strip(),
        build_date=os.environ.get("REPATDESK_BUILD_DATE", "").strip(),
    )
