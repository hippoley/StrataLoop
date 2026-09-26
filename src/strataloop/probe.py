from __future__ import annotations

from .models import FailureEpisode, ProbeStage


def next_probe_stage(
    failure: FailureEpisode,
    *,
    current: ProbeStage = ProbeStage.OBSERVE,
    positive_observations: int = 0,
    explicit_acceptances: int = 0,
) -> ProbeStage:
    """Advance authority gradually; high-risk failures stay non-actuating."""

    if current is ProbeStage.OBSERVE:
        return ProbeStage.SHADOW if positive_observations >= 2 else ProbeStage.OBSERVE

    if current is ProbeStage.SHADOW:
        if positive_observations >= 5:
            return ProbeStage.SUGGEST
        return ProbeStage.SHADOW

    if current is ProbeStage.SUGGEST:
        if failure.risk >= 0.7:
            return ProbeStage.SUGGEST
        if explicit_acceptances >= 3 and failure.reversibility >= 0.7:
            return ProbeStage.REVERSIBLE_ACTION
        return ProbeStage.SUGGEST

    if current is ProbeStage.REVERSIBLE_ACTION:
        if failure.risk < 0.5 and explicit_acceptances >= 8:
            return ProbeStage.PROMOTE
        return ProbeStage.REVERSIBLE_ACTION

    return ProbeStage.PROMOTE
