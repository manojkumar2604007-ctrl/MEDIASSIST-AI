import assert from "node:assert/strict";
import test from "node:test";

import {
  RAG_SOURCE_TYPE_LABELS,
  SUGGESTED_AI_QUESTIONS,
  validateAiQuestionInput,
  validateConversationTitle,
} from "../lib/phase8-validation.ts";

test("AI question and conversation title validation enforce Phase 8 bounds", () => {
  assert.equal(SUGGESTED_AI_QUESTIONS.length, 5);
  assert.equal(RAG_SOURCE_TYPE_LABELS.OCT_REPORT, "OCT Report");

  assert.equal(
    validateAiQuestionInput("a"),
    "Enter a question of at least 2 characters."
  );
  assert.equal(
    validateAiQuestionInput("x".repeat(2001)),
    "Question must not exceed 2,000 characters."
  );
  assert.equal(
    validateAiQuestionInput("Summarize my latest eye examination."),
    null
  );

  assert.equal(
    validateConversationTitle(" "),
    "Conversation title must be at least 2 characters."
  );
  assert.equal(validateConversationTitle("OCT Follow-Up Questions"), null);
});
