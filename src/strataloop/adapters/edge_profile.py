from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Mapping

from .learned_candidate import (
    LearnedCandidateEvidenceError,
    LearnedCandidateManifest,
    LearnedPolicyMeasurement,
)


@dataclass(frozen=True)
class EdgeRuntimeProfile:
    model_sha256: str
    data_sha256: str
    cases: int
    p95_latency_ms: float
    peak_rss_mb: float
    energy_per_case_mj: float | None
    ttft_ms: float | None
    ttft_supported: bool
    host: Mapping[str, Any]

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "EdgeRuntimeProfile":
        if raw.get("measurement_version") != "nluslot.edge_profile.v1":
            raise LearnedCandidateEvidenceError(
                "unsupported edge runtime profile version"
            )
        model = raw.get("model") or {}
        data = raw.get("data") or {}
        runtime = raw.get("runtime") or {}
        latency = runtime.get("latency") or {}

        model_sha = str(model.get("sha256") or "")
        data_sha = str(data.get("sha256") or "")
        if len(model_sha) != 64:
            raise LearnedCandidateEvidenceError("edge profile model sha256 is required")
        if len(data_sha) != 64:
            raise LearnedCandidateEvidenceError("edge profile data sha256 is required")
        if latency.get("p95_ms") is None:
            raise LearnedCandidateEvidenceError("edge profile p95 latency is required")
        if runtime.get("peak_rss_mb") is None:
            raise LearnedCandidateEvidenceError("edge profile peak RSS is required")

        return cls(
            model_sha256=model_sha,
            data_sha256=data_sha,
            cases=int(data.get("cases") or 0),
            p95_latency_ms=float(latency["p95_ms"]),
            peak_rss_mb=float(runtime["peak_rss_mb"]),
            energy_per_case_mj=(
                float(runtime["energy_per_case_mj"])
                if runtime.get("energy_per_case_mj") is not None
                else None
            ),
            ttft_ms=(
                float(runtime["ttft_ms"])
                if runtime.get("ttft_ms") is not None
                else None
            ),
            ttft_supported=bool(runtime.get("ttft_supported")),
            host=(
                raw.get("host")
                if isinstance(raw.get("host"), Mapping)
                else {}
            ),
        )

    @classmethod
    def from_json(cls, path: str | Path) -> "EdgeRuntimeProfile":
        return cls.from_mapping(
            json.loads(Path(path).read_text(encoding="utf-8"))
        )


def bind_edge_profile(
    manifest: LearnedCandidateManifest,
    measurement: LearnedPolicyMeasurement,
    profile: EdgeRuntimeProfile,
) -> LearnedPolicyMeasurement:
    if profile.model_sha256 != manifest.model_sha256:
        raise LearnedCandidateEvidenceError(
            "edge runtime profile was measured on a different checkpoint"
        )
    if profile.cases < 1:
        raise LearnedCandidateEvidenceError(
            "edge runtime profile must include at least one measured case"
        )

    return replace(
        measurement,
        latency_ms=profile.p95_latency_ms,
        runtime_ram_mb=profile.peak_rss_mb,
        runtime_energy_mj=profile.energy_per_case_mj,
    )
