"""Explicit source-path identity for independent exchange data routes.

This module records provenance only; it does not perform HTTP requests or
authenticate. Venue adapters own transport and credential handling.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class DataAccessPath(str, Enum):
    PUBLIC = "public"
    AUTHENTICATED = "authenticated"


@dataclass(frozen=True)
class SourceMetadata:
    """Provenance attached to every observation before canonical normalization."""

    venue: str
    access_path: DataAccessPath
    transport: str
    endpoint_id: str
    credential_profile: Optional[str] = None
    auth_scope_verified: bool = False

    def __post_init__(self):
        for field_name in ("venue", "transport", "endpoint_id"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        if not isinstance(self.access_path, DataAccessPath):
            raise ValueError("access_path must be a DataAccessPath")
        if not isinstance(self.auth_scope_verified, bool):
            raise ValueError("auth_scope_verified must be a boolean")
        if self.access_path is DataAccessPath.PUBLIC:
            if self.credential_profile is not None:
                raise ValueError("public path must not carry a credential profile")
            if self.auth_scope_verified:
                raise ValueError("public path cannot claim authenticated scope verification")
        else:
            if not isinstance(self.credential_profile, str) or not self.credential_profile.strip():
                raise ValueError("authenticated path requires a non-secret credential profile name")

    @property
    def trust_eligible_by_access_policy(self) -> bool:
        """Authenticated observations stay provisional until read scope is verified."""
        return (
            self.access_path is DataAccessPath.PUBLIC
            or self.auth_scope_verified
        )

    @property
    def source_id(self) -> str:
        """Stable route identity; credentials and secret values are never included."""
        return ":".join((
            self.venue.strip().lower(),
            self.access_path.value,
            self.transport.strip().lower(),
            self.endpoint_id.strip(),
        ))
