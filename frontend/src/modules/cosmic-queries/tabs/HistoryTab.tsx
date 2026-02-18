import { useState, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Button, Modal, LoadingSpinner } from "@/shared/components";
import SavedQueryItem from "../components/SavedQueryItem";
import { useHistory, useSavedQueries, useToggleFavorite, useSaveQuery, useDeleteSavedQuery } from "../api";

interface HistoryTabProps {
  onLoadQuery: (params: Record<string, unknown>) => void;
}

export default function HistoryTab({ onLoadQuery }: HistoryTabProps) {
  const { t } = useTranslation("modules");
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveDescription, setSaveDescription] = useState("");
  const [saveParams, setSaveParams] = useState<Record<string, unknown>>({});
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const historyQuery = useHistory();
  const savedQueriesQuery = useSavedQueries();
  const toggleFavorite = useToggleFavorite();
  const saveQuery = useSaveQuery();
  const deleteQuery = useDeleteSavedQuery();

  const handleSaveOpen = useCallback((params: Record<string, unknown>) => {
    setSaveParams(params);
    setSaveName("");
    setSaveDescription("");
    setSaveModalOpen(true);
  }, []);

  const handleSaveSubmit = useCallback(() => {
    if (!saveName.trim()) return;
    saveQuery.mutate(
      { name: saveName, description: saveDescription || undefined, query_params: saveParams },
      { onSuccess: () => setSaveModalOpen(false) },
    );
  }, [saveName, saveDescription, saveParams, saveQuery]);

  return (
    <div className="space-y-6">
      {/* History section */}
      <div>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">{t("cosmicQueries.history.recentQueries")}</h3>
        {historyQuery.isLoading && <LoadingSpinner size="sm" />}
        {historyQuery.data && historyQuery.data.length === 0 && (
          <p className="text-sm text-text-tertiary">{t("cosmicQueries.history.noHistory")}</p>
        )}
        {historyQuery.data && historyQuery.data.length > 0 && (
          <div className="space-y-2">
            {historyQuery.data.map((entry) => (
              <div
                key={entry.id}
                className="flex items-center justify-between rounded border border-graphite bg-slate px-4 py-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm text-text-primary">{entry.display_label}</p>
                  <p className="text-xs text-text-tertiary">
                    {entry.result_count} {t("cosmicQueries.history.results")} -- {new Date(entry.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="ml-4 flex items-center gap-2">
                  <button
                    onClick={() => toggleFavorite.mutate(entry.id)}
                    className={`text-sm ${entry.is_favorite ? "text-stellar" : "text-text-tertiary hover:text-stellar"}`}
                    aria-label={entry.is_favorite ? t("cosmicQueries.history.removeFavorite") : t("cosmicQueries.history.addFavorite")}
                  >
                    {entry.is_favorite ? "[*]" : "[ ]"}
                  </button>
                  <Button variant="ghost" size="sm" onClick={() => handleSaveOpen(entry.query_params)}>
                    {t("cosmicQueries.history.save")}
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onLoadQuery(entry.query_params)}>
                    {t("cosmicQueries.history.load")}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Saved queries section */}
      <div>
        <h3 className="mb-3 text-sm font-medium text-text-secondary">{t("cosmicQueries.history.savedQueries")}</h3>
        {savedQueriesQuery.isLoading && <LoadingSpinner size="sm" />}
        {savedQueriesQuery.data && savedQueriesQuery.data.length === 0 && (
          <p className="text-sm text-text-tertiary">{t("cosmicQueries.history.noSaved")}</p>
        )}
        {savedQueriesQuery.data && savedQueriesQuery.data.length > 0 && (
          <div className="space-y-2">
            {savedQueriesQuery.data.map((q) => (
              <SavedQueryItem
                key={q.id}
                query={q}
                onLoad={onLoadQuery}
                onDelete={(id) => {
                  setDeletingId(id);
                  deleteQuery.mutate(id, { onSettled: () => setDeletingId(null) });
                }}
                isDeleting={deleteQuery.isPending && deletingId === q.id}
              />
            ))}
          </div>
        )}
      </div>

      {/* Save modal */}
      <Modal open={saveModalOpen} onClose={() => setSaveModalOpen(false)}>
        <h2 className="mb-4 text-lg font-semibold text-text-primary">{t("cosmicQueries.history.saveQuery")}</h2>
        <div className="space-y-3">
          <div>
            <label htmlFor="save-name" className="mb-1 block text-sm text-text-secondary">
              {t("cosmicQueries.history.name")}
            </label>
            <input
              id="save-name"
              type="text"
              value={saveName}
              onChange={(e) => setSaveName(e.target.value)}
              className="w-full rounded border border-graphite bg-obsidian px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="save-desc" className="mb-1 block text-sm text-text-secondary">
              {t("cosmicQueries.history.descriptionOptional")}
            </label>
            <input
              id="save-desc"
              type="text"
              value={saveDescription}
              onChange={(e) => setSaveDescription(e.target.value)}
              className="w-full rounded border border-graphite bg-obsidian px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setSaveModalOpen(false)}>
              {t("cosmicQueries.history.cancel")}
            </Button>
            <Button onClick={handleSaveSubmit} disabled={!saveName.trim()} isLoading={saveQuery.isPending}>
              {t("cosmicQueries.history.save")}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
