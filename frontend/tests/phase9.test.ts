import assert from "node:assert/strict";
import test from "node:test";

import {
  FUNDUS_AI_LABEL_NOTICE,
  FUNDUS_AI_MEDICAL_DISCLAIMER,
  formatPredictionScorePercent,
  getFundusProcessingStatusMeta,
  getFundusReviewStatusMeta,
  validateFundusAiReviewInput,
} from "../lib/phase9-validation.ts";

test("Phase 9 Fundus AI review validation, score formatting, and safety labels work", () => {
  assert.match(FUNDUS_AI_LABEL_NOTICE, /NOT A CONFIRMED DIAGNOSIS/i);
  assert.match(FUNDUS_AI_MEDICAL_DISCLAIMER, /not a confirmed diagnosis/i);

  assert.equal(validateFundusAiReviewInput("ACCEPTED", ""), null);
  assert.notEqual(validateFundusAiReviewInput("REJECTED", "   "), null);
  assert.notEqual(
    validateFundusAiReviewInput("REQUIRES_FURTHER_REVIEW", ""),
    null
  );
  assert.equal(
    validateFundusAiReviewInput(
      "REJECTED",
      "Optic disc glare obscures neural rim."
    ),
    null
  );

  assert.equal(formatPredictionScorePercent(0.8125), "81.3%");
  assert.equal(formatPredictionScorePercent(null), "N/A");

  assert.equal(getFundusProcessingStatusMeta("COMPLETED").tone, "green");
  assert.equal(getFundusProcessingStatusMeta("FAILED").tone, "red");
  assert.equal(getFundusReviewStatusMeta("REQUIRES_FURTHER_REVIEW").tone, "blue");
});
