"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  BrainCircuit,
  Check,
  Copy,
  Database,
  ExternalLink,
  MessageSquarePlus,
  RefreshCw,
  RotateCw,
  Send,
  Trash2,
} from "lucide-react";

import { AiConsentBanner } from "@/components/ai/ai-consent-banner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useAuth } from "@/hooks/use-auth";
import {
  RAG_SOURCE_TYPE_LABELS,
  SUGGESTED_AI_QUESTIONS,
  validateAiQuestionInput,
} from "@/lib/phase8-validation";
import { listAuthorizedPatients } from "@/services/medical-records";
import { getMedicalDocumentDownloadUrl } from "@/services/medical-documents";
import {
  archiveAiConversation,
  createAiConversation,
  enableMyAiConsent,
  getAiCapabilities,
  getAiConversationDetail,
  getMyAiConsent,
  getPatientRagIndexStatus,
  indexPatientRecordsForRag,
  listAiConversations,
  rebuildPatientRagIndex,
  revokeMyAiConsent,
  sendAiChatMessage,
} from "@/services/rag-ai";
import type { AuthorizedPatientSummary } from "@/types/medical-record";
import type {
  AiCapabilities,
  AiConsentStatus,
  AiConversationDetail,
  AiConversationSummary,
  RagIndexStatus,
} from "@/types/rag-ai";

interface AiAssistantPanelProps {
  mode: "patient" | "doctor";
  onNavigateTab?: (tab: string) => void;
}

export function AiAssistantPanel({
  mode,
  onNavigateTab,
}: AiAssistantPanelProps) {
  const { user, authorizedRequest } = useAuth();

  const [capabilities, setCapabilities] = useState<AiCapabilities | null>(null);
  const [aiConsent, setAiConsent] = useState<AiConsentStatus | null>(null);
  const [doctorPatients, setDoctorPatients] = useState<
    AuthorizedPatientSummary[]
  >([]);
  const [targetPatientId, setTargetPatientId] = useState<string>("");

  const [indexStatus, setIndexStatus] = useState<RagIndexStatus | null>(null);
  const [indexingBusy, setIndexingBusy] = useState(false);

  const [conversations, setConversations] = useState<AiConversationSummary[]>([]);
  const [activeConv, setActiveConv] = useState<AiConversationDetail | null>(
    null
  );
  const [question, setQuestion] = useState("");
  const [lastFailedQuestion, setLastFailedQuestion] = useState<string | null>(
    null
  );
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [confirmArchiveConv, setConfirmArchiveConv] = useState(false);

  const [loading, setLoading] = useState(true);
  const [consentBusy, setConsentBusy] = useState(false);
  const [toast, setToast] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const effectivePatientId =
    mode === "patient" ? user?.id ?? "" : targetPatientId;

  const refreshIndexAndConversations = useCallback(
    async (patientId: string) => {
      const [convRes, idxRes] = await Promise.all([
        listAiConversations(authorizedRequest),
        patientId
          ? getPatientRagIndexStatus(authorizedRequest, patientId)
          : Promise.resolve(null),
      ]);
      if (convRes.ok && convRes.data) {
        setConversations(convRes.data.conversations);
      }
      if (idxRes && idxRes.ok && idxRes.data) {
        setIndexStatus(idxRes.data);
      }
    },
    [authorizedRequest]
  );

  const loadInitial = useCallback(async () => {
    setLoading(true);
    const capRes = await getAiCapabilities(authorizedRequest);
    if (capRes.ok && capRes.data) {
      setCapabilities(capRes.data);
    }

    if (mode === "patient") {
      const consentRes = await getMyAiConsent(authorizedRequest);
      if (consentRes.ok && consentRes.data) {
        setAiConsent(consentRes.data);
      }
      if (user?.id) {
        await refreshIndexAndConversations(user.id);
      }
    } else {
      const [ptRes, convRes] = await Promise.all([
        listAuthorizedPatients(authorizedRequest),
        listAiConversations(authorizedRequest),
      ]);
      if (ptRes.ok && ptRes.data) {
        setDoctorPatients(ptRes.data.patients);
      }
      if (convRes.ok && convRes.data) {
        setConversations(convRes.data.conversations);
      }
    }
    setLoading(false);
  }, [authorizedRequest, mode, refreshIndexAndConversations, user?.id]);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  useEffect(() => {
    if (mode === "doctor" && targetPatientId) {
      void getPatientRagIndexStatus(authorizedRequest, targetPatientId).then(
        (res) => {
          if (res.ok && res.data) {
            setIndexStatus(res.data);
          } else {
            setIndexStatus(null);
          }
        }
      );
    }
  }, [authorizedRequest, mode, targetPatientId]);

  const handleOpenConversation = async (conversationId: string) => {
    const res = await getAiConversationDetail(
      authorizedRequest,
      conversationId
    );
    if (res.ok && res.data) {
      setActiveConv(res.data);
      if (mode === "doctor" && res.data.patient_user_id) {
        setTargetPatientId(res.data.patient_user_id);
      }
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to load conversation.",
      });
    }
  };

  const handleNewConversation = async () => {
    if (mode === "doctor" && !targetPatientId) {
      setToast({
        type: "error",
        text: "Select an authorized patient before starting a clinician AI conversation.",
      });
      return;
    }
    const res = await createAiConversation(authorizedRequest, {
      patientUserId: mode === "doctor" ? targetPatientId : undefined,
      conversationTitle:
        mode === "doctor"
          ? "Clinician Eye-Care AI Session"
          : "My Eye-Care AI Assistant",
    });
    if (res.ok && res.data) {
      await refreshIndexAndConversations(effectivePatientId);
      await handleOpenConversation(res.data.id);
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to create AI conversation.",
      });
    }
  };

  const submitQuestionText = async (rawQuestion: string) => {
    const err = validateAiQuestionInput(rawQuestion);
    if (err) {
      setToast({ type: "error", text: err });
      return;
    }

    setSending(true);
    setToast(null);
    setLastFailedQuestion(null);

    let convId = activeConv?.id ?? "";
    if (!convId) {
      if (mode === "doctor" && !targetPatientId) {
        setToast({
          type: "error",
          text: "Select an authorized patient first.",
        });
        setSending(false);
        return;
      }
      const created = await createAiConversation(authorizedRequest, {
        patientUserId: mode === "doctor" ? targetPatientId : undefined,
        conversationTitle: rawQuestion.trim().slice(0, 60),
      });
      if (!created.ok || !created.data) {
        setToast({
          type: "error",
          text: created.errorMessage ?? "Unable to start AI conversation.",
        });
        setSending(false);
        return;
      }
      convId = created.data.id;
    }

    const res = await sendAiChatMessage(
      authorizedRequest,
      convId,
      rawQuestion.trim()
    );
    if (res.ok && res.data) {
      setQuestion("");
      await Promise.all([
        handleOpenConversation(convId),
        refreshIndexAndConversations(effectivePatientId),
      ]);
    } else {
      setLastFailedQuestion(rawQuestion.trim());
      setToast({
        type: "error",
        text: res.errorMessage ?? "AI request could not be completed.",
      });
      await handleOpenConversation(convId);
    }
    setSending(false);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitQuestionText(question);
  };

  const handleIndexAction = async (rebuild: boolean) => {
    if (!effectivePatientId) return;
    setIndexingBusy(true);
    setToast(null);
    const res = rebuild
      ? await rebuildPatientRagIndex(authorizedRequest, effectivePatientId)
      : await indexPatientRecordsForRag(authorizedRequest, effectivePatientId);
    if (res.ok && res.data) {
      await refreshIndexAndConversations(effectivePatientId);
      setToast({
        type: "success",
        text: `Indexed ${res.data.documents_indexed} source(s) into ${res.data.chunks_created} embedding chunk(s).`,
      });
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to index clinical records.",
      });
    }
    setIndexingBusy(false);
  };

  const handleOpenSourceDocument = async (documentId: string) => {
    const res = await getMedicalDocumentDownloadUrl(
      authorizedRequest,
      documentId
    );
    if (res.ok && res.data) {
      window.open(res.data.signed_url, "_blank", "noopener,noreferrer");
    } else {
      setToast({
        type: "error",
        text: res.errorMessage ?? "Unable to open source document.",
      });
    }
  };

  const aiConsentActive =
    mode === "patient"
      ? Boolean(aiConsent?.is_enabled)
      : Boolean(indexStatus?.ai_consent_enabled);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sky-100 bg-white p-6 shadow-sm">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="blue">AI Eye Assistant (RAG + Gemini)</Badge>
            <Badge tone="green">Non-Diagnostic Information Support</Badge>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-[#0f2b4c]">
            {mode === "patient"
              ? "My Eye-Care AI Information Assistant"
              : "Clinician Grounded AI Record Assistant"}
          </h2>
          <p className="text-sm text-slate-600">
            Ask questions grounded exclusively in indexed, authorized ophthalmic
            records and clinician-reviewed documents with explicit source
            citations.
          </p>
        </div>

        <Button
          size="sm"
          variant="secondary"
          onClick={() => void loadInitial()}
          disabled={loading}
        >
          <RefreshCw
            className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          Refresh
        </Button>
      </div>

      {capabilities &&
      (!capabilities.gemini_configured || !capabilities.gemini_model_configured) ? (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-xs text-amber-950">
          <strong>Runtime Gemini Notice:</strong> {capabilities.message} Local
          chunking, {capabilities.embedding_dimension}-d embeddings, and vector
          indexing remain operational; live Gemini generation requires{" "}
          <code>GEMINI_API_KEY</code> and <code>GEMINI_MODEL</code> in{" "}
          <code>backend/.env</code>.
        </div>
      ) : null}

      {mode === "patient" ? (
        <AiConsentBanner
          consent={aiConsent}
          busy={consentBusy}
          onEnable={async () => {
            setConsentBusy(true);
            const res = await enableMyAiConsent(authorizedRequest);
            if (res.ok && res.data) {
              setAiConsent(res.data);
              if (user?.id) {
                await refreshIndexAndConversations(user.id);
              }
              setToast({
                type: "success",
                text: "AI processing permission enabled.",
              });
            }
            setConsentBusy(false);
          }}
          onRevoke={async () => {
            setConsentBusy(true);
            const res = await revokeMyAiConsent(
              authorizedRequest,
              "Patient revoked permission from dashboard"
            );
            if (res.ok && res.data) {
              setAiConsent(res.data);
              if (user?.id) {
                await refreshIndexAndConversations(user.id);
              }
              setToast({
                type: "success",
                text: "AI processing permission revoked.",
              });
            }
            setConsentBusy(false);
          }}
        />
      ) : null}

      {toast ? (
        <div
          role="status"
          className={`flex items-center gap-2.5 rounded-2xl border px-4 py-3 text-sm ${
            toast.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-rose-200 bg-rose-50 text-rose-950"
          }`}
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="flex-1">{toast.text}</span>
          {lastFailedQuestion ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => void submitQuestionText(lastFailedQuestion)}
              disabled={sending}
            >
              <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry
            </Button>
          ) : null}
        </div>
      ) : null}

      {/* Indexing Status Bar */}
      {mode === "doctor" ? (
        <Card className="border-sky-100">
          <CardHeader className="pb-3">
            <CardTitle className="text-base">
              Select Authorized Patient Context
            </CardTitle>
            <CardDescription>
              Doctor AI queries require verified clinician status, clinical
              consent, and patient opt-in AI processing permission.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center gap-3 text-xs">
            <select
              value={targetPatientId}
              onChange={(e) => {
                setTargetPatientId(e.target.value);
                setActiveConv(null);
              }}
              className="min-w-64 rounded-xl border border-slate-300 px-3 py-2"
            >
              <option value="">-- Choose Consented Patient --</option>
              {doctorPatients.map((pt) => (
                <option key={pt.patient_user_id} value={pt.patient_user_id}>
                  {pt.patient_name} ({pt.patient_email})
                </option>
              ))}
            </select>
            {targetPatientId && !aiConsentActive ? (
              <Badge tone="amber">
                Patient has not enabled AI processing consent
              </Badge>
            ) : targetPatientId ? (
              <Badge tone="green">Patient AI Consent Enabled</Badge>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {effectivePatientId ? (
        <Card className="border-sky-100">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 py-4 text-xs">
            <div className="flex items-center gap-3">
              <Database
                className="h-5 w-5 text-[#0f3460]"
                aria-hidden="true"
              />
              <div>
                <p className="font-semibold text-[#0f2b4c]">
                  Knowledge Index Status:{" "}
                  {indexStatus?.indexed_sources_count ?? 0} approved source(s) •{" "}
                  {indexStatus?.active_chunks_count ?? 0} vector chunk(s)
                </p>
                <p className="text-slate-500">
                  Only finalized clinical records and reviewed/processed
                  documents are indexed.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={indexingBusy}
                onClick={() => void handleIndexAction(false)}
              >
                {indexingBusy ? "Indexing..." : "Sync Approved Records"}
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={indexingBusy}
                onClick={() => void handleIndexAction(true)}
              >
                Rebuild Index
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {/* Main Chat Layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Conversation Sidebar */}
        <Card className="border-sky-100 lg:col-span-4">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-base">Conversations</CardTitle>
              <Button size="sm" onClick={() => void handleNewConversation()}>
                <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                New Chat
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {conversations.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
                No conversations yet. Start a new chat or click a suggested
                question.
              </p>
            ) : (
              conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => void handleOpenConversation(conv.id)}
                  className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                    activeConv?.id === conv.id
                      ? "border-sky-500 bg-sky-50/70 shadow-sm"
                      : "border-slate-200 bg-white hover:border-sky-200"
                  }`}
                >
                  <p className="truncate font-semibold text-[#0f2b4c]">
                    {conv.conversation_title}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {conv.message_count} messages •{" "}
                    {new Date(conv.updated_at).toLocaleDateString()}
                  </p>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        {/* Chat Area + Sources */}
        <Card className="border-sky-100 lg:col-span-8">
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BrainCircuit
                  className="h-5 w-5 text-[#0f3460]"
                  aria-hidden="true"
                />
                <CardTitle className="text-base">
                  {activeConv?.conversation_title || "AI Assistant Workspace"}
                </CardTitle>
              </div>
              {activeConv ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setConfirmArchiveConv(true)}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Clear / Archive
                </Button>
              ) : null}
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            {!aiConsentActive ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
                Patient-specific AI questions are disabled until the patient
                explicitly enables AI processing consent above.
              </div>
            ) : null}

            {/* Suggested Non-Diagnostic Questions */}
            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-500">
                Suggested Questions
              </p>
              <div className="flex flex-wrap gap-2">
                {SUGGESTED_AI_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={!aiConsentActive || sending}
                    onClick={() => void submitQuestionText(q)}
                    className="rounded-full border border-sky-200 bg-sky-50/60 px-3 py-1.5 text-xs font-medium text-[#0f3460] transition hover:bg-sky-100 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {/* Messages */}
            <div className="max-h-[420px] space-y-3 overflow-y-auto rounded-2xl border border-slate-200 bg-slate-50/50 p-4">
              {!activeConv || activeConv.messages.length === 0 ? (
                <p className="py-10 text-center text-xs text-slate-500">
                  Ask a question about your authorized eye-care records,
                  finalized vision tests, or reviewed clinical documents.
                </p>
              ) : (
                activeConv.messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${
                      msg.role === "USER" ? "items-end" : "items-start"
                    }`}
                  >
                    <div
                      className={`max-w-[90%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                        msg.role === "USER"
                          ? "bg-[#0f3460] text-white"
                          : msg.response_status === "FAILED"
                            ? "border border-rose-200 bg-rose-50 text-rose-900"
                            : "border border-sky-100 bg-white text-slate-800 shadow-sm"
                      }`}
                    >
                      <div className="whitespace-pre-wrap">
                        {msg.message_content}
                      </div>

                      {msg.role === "ASSISTANT" &&
                      msg.response_status === "COMPLETED" ? (
                        <div className="mt-2 flex items-center justify-end">
                          <button
                            type="button"
                            onClick={() => {
                              void navigator.clipboard?.writeText(
                                msg.message_content
                              );
                              setCopiedId(msg.id);
                              setTimeout(() => setCopiedId(null), 1500);
                            }}
                            className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-[#0f3460]"
                          >
                            {copiedId === msg.id ? (
                              <>
                                <Check className="h-3 w-3" aria-hidden="true" />
                                Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" aria-hidden="true" />
                                Copy response
                              </>
                            )}
                          </button>
                        </div>
                      ) : null}

                      {/* Source Reference Panel */}
                      {msg.sources.length > 0 ? (
                        <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5">
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-[#0f3460]">
                            Retrieved Authorized Sources ({msg.sources.length})
                          </p>
                          {msg.sources.map((src, sIdx) => (
                            <div
                              key={src.id}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px]"
                            >
                              <div>
                                <span className="font-semibold text-[#0f2b4c]">
                                  [{sIdx + 1}] {src.source_title}
                                </span>
                                <span className="ml-1.5 text-slate-500">
                                  • {RAG_SOURCE_TYPE_LABELS[src.source_type]}
                                  {src.page_number
                                    ? ` • Page ${src.page_number}`
                                    : ""}
                                  {src.source_date
                                    ? ` • ${src.source_date}`
                                    : ""}
                                </span>
                              </div>
                              {src.source_document_id ? (
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleOpenSourceDocument(
                                      src.source_document_id!
                                    )
                                  }
                                  className="inline-flex items-center gap-1 font-medium text-sky-700 hover:underline"
                                >
                                  Open Source
                                  <ExternalLink
                                    className="h-3 w-3"
                                    aria-hidden="true"
                                  />
                                </button>
                              ) : onNavigateTab ? (
                                <button
                                  type="button"
                                  onClick={() => onNavigateTab("eye-records")}
                                  className="font-medium text-sky-700 hover:underline"
                                >
                                  View Record
                                </button>
                              ) : null}
                            </div>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
              {sending ? (
                <div className="text-xs italic text-slate-500">
                  Searching authorized records and generating grounded response...
                </div>
              ) : null}
            </div>

            {/* Question Input Form */}
            <form onSubmit={handleSubmit} className="flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={!aiConsentActive || sending}
                placeholder={
                  aiConsentActive
                    ? "Ask about your authorized eye records or reviewed documents..."
                    : "Enable AI processing consent first..."
                }
                className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none disabled:bg-slate-100"
              />
              <Button type="submit" disabled={!aiConsentActive || sending}>
                <Send className="h-4 w-4" aria-hidden="true" />
                {sending ? "Sending..." : "Ask"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <ConfirmDialog
        open={confirmArchiveConv}
        title="Archive AI Conversation?"
        description="Archiving removes this conversation from active chat lists while preserving audit history."
        confirmLabel="Archive Conversation"
        onCancel={() => setConfirmArchiveConv(false)}
        onConfirm={async () => {
          if (activeConv) {
            await archiveAiConversation(authorizedRequest, activeConv.id);
            setActiveConv(null);
            await refreshIndexAndConversations(effectivePatientId);
          }
          setConfirmArchiveConv(false);
        }}
      />
    </div>
  );
}
