from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Sequence

from .arena import ArenaDecision, ArenaDecisionKind
from .evidence import PromotionAssessment, PromotionDecision
from .models import ImprovementKind


class AuthorityStage(str, Enum):
    CANARY = "canary"
    ACTIVE = "active"
    REVOKED = "revoked"


class AuthorityGrantError(ValueError):
    """Raised when evidence is insufficient to grant execution authority."""


@dataclass(frozen=True)
class AuthorityGrant:
    """Evidence-bound permission for a learned policy to influence production.

    A model checkpoint existing, parsing successfully, or winning a shadow
    comparison is not enough. The grant binds authority to one exact contender,
    model hash, evidence digest, rollout stage, and optional semantic slices.
    """

    grant_id: str
    contender_id: str
    model_sha256: str
    evidence_digest: str
    stage: AuthorityStage
    max_traffic_fraction: float
    allowed_slices: tuple[str, ...] = ()
    rollback_guards: Mapping[str, float] = field(default_factory=dict)
    production_verified: bool = False

    def __post_init__(self) -> None:
        if len(self.model_sha256) != 64:
            raise ValueError("model_sha256 must be a full SHA-256")
        if not self.evidence_digest:
            raise ValueError("evidence_digest is required")
        if not 0.0 <= self.max_traffic_fraction <= 1.0:
            raise ValueError("max_traffic_fraction must be in [0, 1]")
        if self.stage is AuthorityStage.CANARY:
            if not 0.0 < self.max_traffic_fraction < 1.0:
                raise ValueError("canary authority must use partial traffic")
        if self.stage is AuthorityStage.ACTIVE:
            if not self.production_verified:
                raise ValueError(
                    "active authority requires explicit production verification"
                )
            if self.max_traffic_fraction != 1.0:
                raise ValueError("active authority must cover full traffic")
        if self.stage is AuthorityStage.REVOKED and self.max_traffic_fraction != 0.0:
            raise ValueError("revoked authority must have zero traffic")


@dataclass(frozen=True)
class AuthorityDecision:
    granted: bool
    reason: str
    grant: AuthorityGrant | None = None


class AuthorityIssuer:
    """Translate accepted learning evidence into bounded execution authority."""

    def issue_canary(
        self,
        *,
        arena: ArenaDecision,
        promotion: PromotionAssessment,
        model_sha256: str,
        evidence_digest: str,
        traffic_fraction: float = 0.05,
        allowed_slices: Sequence[str] = (),
        rollback_guards: Mapping[str, float] | None = None,
    ) -> AuthorityDecision:
        if arena.kind is not ArenaDecisionKind.SELECT_CANDIDATE:
            return AuthorityDecision(
                False,
                "no candidate beat the incumbent; authority remains unchanged",
            )
        if arena.selection is None:
            return AuthorityDecision(False, "arena selection is missing")

        winner = arena.selection.winner
        if winner.proposal.kind is not ImprovementKind.WEIGHTS:
            return AuthorityDecision(
                False,
                "authority grants are only needed for learned weight candidates",
            )
        if promotion.decision is not PromotionDecision.ACCEPT:
            return AuthorityDecision(
                False,
                "held-out promotion evidence did not accept the frozen winner",
            )

        grant = AuthorityGrant(
            grant_id=f"canary:{winner.contender_id}:{model_sha256[:12]}",
            contender_id=winner.contender_id,
            model_sha256=model_sha256,
            evidence_digest=evidence_digest,
            stage=AuthorityStage.CANARY,
            max_traffic_fraction=traffic_fraction,
            allowed_slices=tuple(allowed_slices),
            rollback_guards=dict(rollback_guards or {}),
            production_verified=False,
        )
        return AuthorityDecision(
            True,
            "shadow winner passed held-out promotion gates; bounded canary authority granted",
            grant,
        )

    def activate(
        self,
        canary: AuthorityGrant,
        *,
        production_verified: bool,
        production_evidence_digest: str,
    ) -> AuthorityDecision:
        if canary.stage is not AuthorityStage.CANARY:
            return AuthorityDecision(False, "only canary authority can be activated")
        if not production_verified:
            return AuthorityDecision(
                False,
                "production evidence is not explicitly verified",
            )
        if not production_evidence_digest:
            return AuthorityDecision(False, "production evidence digest is required")

        active = AuthorityGrant(
            grant_id=canary.grant_id.replace("canary:", "active:", 1),
            contender_id=canary.contender_id,
            model_sha256=canary.model_sha256,
            evidence_digest=production_evidence_digest,
            stage=AuthorityStage.ACTIVE,
            max_traffic_fraction=1.0,
            allowed_slices=canary.allowed_slices,
            rollback_guards=canary.rollback_guards,
            production_verified=True,
        )
        return AuthorityDecision(
            True,
            "canary survived explicit production verification",
            active,
        )

    def revoke(
        self,
        grant: AuthorityGrant,
        *,
        reason: str,
        evidence_digest: str,
    ) -> AuthorityGrant:
        if not reason:
            raise AuthorityGrantError("revocation reason is required")
        if not evidence_digest:
            raise AuthorityGrantError("revocation evidence digest is required")
        return AuthorityGrant(
            grant_id=grant.grant_id.replace(
                f"{grant.stage.value}:",
                "revoked:",
                1,
            ),
            contender_id=grant.contender_id,
            model_sha256=grant.model_sha256,
            evidence_digest=evidence_digest,
            stage=AuthorityStage.REVOKED,
            max_traffic_fraction=0.0,
            allowed_slices=grant.allowed_slices,
            rollback_guards=grant.rollback_guards,
            production_verified=grant.production_verified,
        )
