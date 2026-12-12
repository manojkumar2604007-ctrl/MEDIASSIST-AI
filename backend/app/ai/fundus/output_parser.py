from typing import Any, Mapping, Optional

from fastapi import status
import torch

from app.ai.fundus.model_adapter import ParsedClassScore
from app.core.exceptions import AppError
from app.models.fundus_ai import FUNDUS_AI_LABEL_NOTICE


def parse_classification_logits(
    logits: torch.Tensor,
    *,
    id2label: Optional[Mapping[int | str, str]] = None,
) -> list[ParsedClassScore]:
    """Convert raw model logits (1, num_classes) into sorted normalized probability scores."""
    if logits.ndim != 2 or logits.shape[0] != 1 or logits.shape[1] < 1:
        raise AppError(
            message="Fundus AI model returned an invalid prediction tensor shape.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="FUNDUS_AI_INVALID_OUTPUT",
        )

    if not bool(torch.isfinite(logits).all()):
        raise AppError(
            message="Fundus AI model returned non-finite prediction logits.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="FUNDUS_AI_INVALID_OUTPUT",
        )

    probs = torch.softmax(logits.detach().to("cpu", dtype=torch.float32), dim=-1)[0]
    raw_logits = logits.detach().to("cpu", dtype=torch.float32)[0]

    label_map = id2label or {0: "Non-glaucoma", 1: "Glaucoma"}
    scores: list[tuple[int, str, float, float]] = []
    for idx in range(int(probs.shape[0])):
        prob = float(probs[idx].item())
        if prob < 0.0:
            prob = 0.0
        elif prob > 1.0:
            prob = 1.0
        raw_logit = float(raw_logits[idx].item())
        label = (
            label_map.get(idx)
            or label_map.get(str(idx))
            or f"Class {idx}"
        )
        scores.append((idx, str(label), round(prob, 6), round(raw_logit, 6)))

    scores.sort(key=lambda item: item[2], reverse=True)

    parsed: list[ParsedClassScore] = []
    for rank, (class_idx, label, prob, raw_logit) in enumerate(scores, start=1):
        meta: dict[str, Any] = {
            "class_index": class_idx,
            "is_primary_prediction": rank == 1,
            "rank_order": rank,
            "raw_logit": raw_logit,
            "classification_notice": FUNDUS_AI_LABEL_NOTICE,
        }
        parsed.append(
            ParsedClassScore(
                label=label,
                score=prob,
                rank_order=rank,
                classification_notice=FUNDUS_AI_LABEL_NOTICE,
                metadata=meta,
            )
        )
    return parsed
