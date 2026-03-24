import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button, LoadingSpinner } from "@/shared/components";
import { useInterpretQuery } from "../hooks";
import type { InterpretQueryResponse } from "@/api/types";
import type { InterpretStep } from "../types";

interface NLQueryInputProps {
  onParamsParsed: (response: InterpretQueryResponse) => void;
  isLLMAvailable: boolean;
}

const STEP_LABELS: Record<InterpretStep, string> = {
  analyzing: "nlStepAnalyzing",
  resolving: "nlStepResolving",
  ready: "nlStepReady",
};

const STEP_ORDER: InterpretStep[] = ["analyzing", "resolving", "ready"];

export default function NLQueryInput({ onParamsParsed, isLLMAvailable }: NLQueryInputProps) {
  const { t } = useTranslation("modules");
  const [query, setQuery] = useState("");
  const [activeStep, setActiveStep] = useState<InterpretStep | null>(null);
  const [completedSteps, setCompletedSteps] = useState<InterpretStep[]>([]);
  const [result, setResult] = useState<InterpretQueryResponse | null>(null);
  const [editMode, setEditMode] = useState(false);
  const [editedResult, setEditedResult] = useState<InterpretQueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const interpretMutation = useInterpretQuery();

  const handleInterpret = useCallback(async () => {
    if (!query.trim()) return;
    setError(null);
    setResult(null);
    setEditedResult(null);
    setEditMode(false);
    setCompletedSteps([]);

    // Step 1: Analyzing
    setActiveStep("analyzing");

    interpretMutation.mutate(
      { query: query.trim() },
      {
        onSuccess: (data) => {
          setCompletedSteps(["analyzing"]);

          // Step 2: Resolving (if object detected)
          if (data.object_name) {
            setActiveStep("resolving");
            // Short delay for visual feedback
            setTimeout(() => {
              setCompletedSteps(["analyzing", "resolving"]);
              setActiveStep("ready");
              setTimeout(() => {
                setCompletedSteps(["analyzing", "resolving", "ready"]);
                setActiveStep(null);
                setResult(data);
                setEditedResult(data);
              }, 400);
            }, 500);
          } else {
            // Skip resolving step
            setActiveStep("ready");
            setTimeout(() => {
              setCompletedSteps(["analyzing", "ready"]);
              setActiveStep(null);
              setResult(data);
              setEditedResult(data);
            }, 400);
          }
        },
        onError: (err) => {
          setActiveStep(null);
          setError(err instanceof Error ? err.message : t("cosmicQueries.search.nlError"));
        },
      },
    );
  }, [query, interpretMutation, t]);

  const handleApply = useCallback(() => {
    if (editedResult) {
      onParamsParsed(editedResult);
    }
  }, [editedResult, onParamsParsed]);

  const isLoading = interpretMutation.isPending;
  const showPipeline = activeStep !== null || completedSteps.length > 0;
  const showPreview = result !== null && activeStep === null;

  return (
    <div className="space-y-3">
      {/* Input row */}
      <div className="flex items-start gap-3">
        <div className="flex-1">
          <label htmlFor="nl-query" className="mb-1 flex items-center gap-2 text-sm text-text-secondary">
            {t("cosmicQueries.search.naturalLanguage")}
            <span
              className={`inline-block h-2 w-2 rounded-full ${isLLMAvailable ? "bg-aurora" : "bg-flare"}`}
              title={isLLMAvailable ? "LLM" : t("cosmicQueries.search.nlUnavailable")}
            />
          </label>
          <textarea
            id="nl-query"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("cosmicQueries.search.nlPlaceholder")}
            rows={2}
            maxLength={500}
            className="w-full resize-none rounded border border-graphite bg-slate px-3 py-2 text-sm text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
          />
          <p className="mt-1 text-right text-xs text-text-tertiary" aria-live="polite">
            {query.length}/500
          </p>
        </div>
        <div className="pt-6">
          <Button
            onClick={handleInterpret}
            disabled={!query.trim() || isLoading}
            isLoading={isLoading}
          >
            {t("cosmicQueries.search.interpret")}
          </Button>
        </div>
      </div>

      {/* Pipeline animation */}
      {showPipeline && (
        <div className="flex items-center gap-4 text-xs">
          {STEP_ORDER.map((step) => {
            const isCompleted = completedSteps.includes(step);
            const isActive = activeStep === step;
            // Skip resolving step if no object
            if (step === "resolving" && result && !result.object_name && !isActive) {
              return null;
            }
            return (
              <div
                key={step}
                className={`flex items-center gap-1.5 transition-opacity duration-300 ${
                  isCompleted || isActive ? "opacity-100" : "opacity-30"
                }`}
              >
                {isCompleted ? (
                  <span className="text-aurora">[OK]</span>
                ) : isActive ? (
                  <LoadingSpinner size="sm" />
                ) : (
                  <span className="text-text-tertiary">[ ]</span>
                )}
                <span className={isCompleted ? "text-text-primary" : "text-text-secondary"}>
                  {t(`cosmicQueries.search.${STEP_LABELS[step]}`)}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {/* Error display */}
      {error && (
        <p className="text-sm text-flare" role="alert">
          {error}
        </p>
      )}

      {/* Preview panel */}
      {showPreview && editedResult && (
        <div className="rounded border border-graphite bg-obsidian p-3 space-y-3">
          <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
            {editedResult.intent && (
              <div>
                <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.intent")} </span>
                <span className="text-text-primary">{editedResult.intent}</span>
              </div>
            )}
            {editedResult.object_name && (
              <div>
                <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.object")} </span>
                <span className="text-text-primary">{editedResult.object_name}</span>
              </div>
            )}
            <div>
              <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.ra")} </span>
              {editMode ? (
                <input
                  type="number"
                  value={editedResult.ra ?? ""}
                  onChange={(e) =>
                    setEditedResult({ ...editedResult, ra: parseFloat(e.target.value) || undefined })
                  }
                  className="w-24 rounded border border-graphite bg-slate px-1 py-0.5 font-data text-xs text-text-primary"
                  step="any"
                />
              ) : (
                <span className="font-data text-text-primary">
                  {editedResult.ra != null ? editedResult.ra.toFixed(4) : "--"}
                </span>
              )}
            </div>
            <div>
              <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.dec")} </span>
              {editMode ? (
                <input
                  type="number"
                  value={editedResult.dec ?? ""}
                  onChange={(e) =>
                    setEditedResult({ ...editedResult, dec: parseFloat(e.target.value) || undefined })
                  }
                  className="w-24 rounded border border-graphite bg-slate px-1 py-0.5 font-data text-xs text-text-primary"
                  step="any"
                />
              ) : (
                <span className="font-data text-text-primary">
                  {editedResult.dec != null ? editedResult.dec.toFixed(4) : "--"}
                </span>
              )}
            </div>
            {editedResult.radius_deg != null && (
              <div>
                <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.radius")} </span>
                {editMode ? (
                  <input
                    type="number"
                    value={editedResult.radius_deg ?? ""}
                    onChange={(e) =>
                      setEditedResult({ ...editedResult, radius_deg: parseFloat(e.target.value) || undefined })
                    }
                    className="w-24 rounded border border-graphite bg-slate px-1 py-0.5 font-data text-xs text-text-primary"
                    step="any"
                  />
                ) : (
                  <span className="font-data text-text-primary">{editedResult.radius_deg}</span>
                )}
              </div>
            )}
            {editedResult.catalogs && editedResult.catalogs.length > 0 && (
              <div>
                <span className="text-text-tertiary">{t("cosmicQueries.nlPreview.catalogs")} </span>
                <span className="font-data text-text-primary">{editedResult.catalogs.join(", ")}</span>
              </div>
            )}
          </div>

          {editedResult.error && (
            <p className="text-xs text-amber">{editedResult.error}</p>
          )}

          {/* Action buttons */}
          <div className="flex gap-2">
            <button
              onClick={() => setEditMode(!editMode)}
              className="rounded px-2 py-1 text-xs text-text-secondary hover:text-text-primary"
            >
              {editMode ? t("cosmicQueries.nlPreview.editDone") : t("cosmicQueries.nlPreview.edit")}
            </button>
            <Button size="sm" onClick={handleApply}>
              {t("cosmicQueries.search.nlApply")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
