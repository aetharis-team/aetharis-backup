import { useState, useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { Button, Modal, LoadingSpinner } from "@/shared/components";
import SavedQueryItem from "../components/SavedQueryItem";
import { useHistory, useSavedQueries, useToggleFavorite, useSaveQuery, useDeleteSavedQuery, useDeleteHistoryEntry, useRenameHistoryEntry } from "../hooks";

const PAGE_SIZE = 10;

interface HistoryTabProps {
  onLoadQuery: (params: Record<string, unknown>) => void;
}

export default function HistoryTab({ onLoadQuery }: HistoryTabProps) {
  const { t } = useTranslation("modules");
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [saveName, setSaveName] = useState("");
  const [saveDescription, setSaveDescription] = useState("");
  const [saveTags, setSaveTags] = useState<string[]>([]);
  const [saveTagInput, setSaveTagInput] = useState("");
  const [saveParams, setSaveParams] = useState<Record<string, unknown>>({});
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [searchFilter, setSearchFilter] = useState("");
  const [page, setPage] = useState(1);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editLabel, setEditLabel] = useState("");

  const historyQuery = useHistory();
  const savedQueriesQuery = useSavedQueries();
  const toggleFavorite = useToggleFavorite();
  const saveQuery = useSaveQuery();
  const deleteQuery = useDeleteSavedQuery();
  const deleteHistory = useDeleteHistoryEntry();
  const renameHistory = useRenameHistoryEntry();

  const filteredHistory = useMemo(() => {
    if (!historyQuery.data) return [];
    if (!searchFilter.trim()) return historyQuery.data;
    const q = searchFilter.toLowerCase();
    return historyQuery.data.filter((e) => e.display_label.toLowerCase().includes(q));
  }, [historyQuery.data, searchFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredHistory.length / PAGE_SIZE));
  const pagedHistory = filteredHistory.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const handleSaveOpen = useCallback((params: Record<string, unknown>) => {
    setSaveParams(params);
    setSaveName("");
    setSaveDescription("");
    setSaveTags([]);
    setSaveTagInput("");
    setSaveModalOpen(true);
  }, []);

  const handleSaveSubmit = useCallback(() => {
    if (!saveName.trim()) return;
    const params = saveTags.length > 0 ? { ...saveParams, _tags: saveTags } : saveParams;
    saveQuery.mutate(
      { name: saveName, description: saveDescription || undefined, query_params: params },
      { onSuccess: () => setSaveModalOpen(false) },
    );
  }, [saveName, saveDescription, saveTags, saveParams, saveQuery]);

  const handleRenameSubmit = useCallback((id: string) => {
    if (!editLabel.trim()) return;
    renameHistory.mutate({ id, display_label: editLabel.trim() }, {
      onSuccess: () => setEditingId(null),
    });
  }, [editLabel, renameHistory]);

  return (
    <div className="space-y-6">
      {/* History section */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-medium text-text-secondary">{t("cosmicQueries.history.recentQueries")}</h3>
          <input
            type="text"
            placeholder={t("cosmicQueries.history.searchPlaceholder")}
            value={searchFilter}
            onChange={(e) => { setSearchFilter(e.target.value); setPage(1); }}
            className="w-48 rounded border border-graphite bg-slate px-2 py-1 text-xs text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
          />
        </div>
        {historyQuery.isLoading && <LoadingSpinner size="sm" />}
        {filteredHistory.length === 0 && !historyQuery.isLoading && (
          <p className="text-sm text-text-tertiary">{t("cosmicQueries.history.noHistory")}</p>
        )}
        {pagedHistory.length > 0 && (
          <div className="space-y-2">
            {pagedHistory.map((entry) => (
              <div
                key={entry.id}
                className="flex items-center justify-between rounded border border-graphite bg-slate px-4 py-3"
              >
                <div className="min-w-0 flex-1">
                  {editingId === entry.id ? (
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={editLabel}
                        onChange={(e) => setEditLabel(e.target.value)}
                        onKeyDown={(e) => { if (e.key === "Enter") handleRenameSubmit(entry.id); if (e.key === "Escape") setEditingId(null); }}
                        className="flex-1 rounded border border-stellar bg-obsidian px-2 py-1 text-sm text-text-primary focus:outline-none"
                        autoFocus
                      />
                      <Button variant="ghost" size="sm" onClick={() => handleRenameSubmit(entry.id)} disabled={!editLabel.trim()}>
                        OK
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                        {t("cosmicQueries.history.cancel")}
                      </Button>
                    </div>
                  ) : (
                    <p
                      role="button"
                      tabIndex={0}
                      className="cursor-pointer truncate text-sm text-text-primary hover:text-stellar"
                      onClick={() => { setEditingId(entry.id); setEditLabel(entry.display_label); }}
                      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setEditingId(entry.id); setEditLabel(entry.display_label); } }}
                      title={t("cosmicQueries.history.clickToRename")}
                    >
                      {entry.display_label}
                    </p>
                  )}
                  <p className="text-xs text-text-tertiary">
                    {entry.result_count} {t("cosmicQueries.history.results")} -- {new Date(entry.created_at).toLocaleString()}
                    {entry.result_summary && "catalogs" in entry.result_summary && (
                      <> -- {(entry.result_summary.catalogs as string[]).join(", ")}</>
                    )}
                    {entry.result_summary && "catalog" in entry.result_summary && (
                      <> -- {String(entry.result_summary.catalog)}</>
                    )}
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
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => deleteHistory.mutate(entry.id)}
                    disabled={deleteHistory.isPending}
                    className="text-flare hover:text-flare/80"
                  >
                    {t("cosmicQueries.history.delete")}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
        {/* Pagination */}
        {totalPages > 1 && (
          <div className="mt-3 flex items-center justify-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page === 1}>
              {t("cosmicQueries.table.prev")}
            </Button>
            <span className="text-xs text-text-tertiary">{page} / {totalPages}</span>
            <Button variant="ghost" size="sm" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page === totalPages}>
              {t("cosmicQueries.table.next")}
            </Button>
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
          <div>
            <label htmlFor="save-tags" className="mb-1 block text-sm text-text-secondary">
              {t("cosmicQueries.history.tagsOptional")}
            </label>
            <div className="flex flex-wrap items-center gap-1">
              {saveTags.map((tag) => (
                <span key={tag} className="flex items-center gap-1 rounded bg-slate px-2 py-0.5 text-xs text-text-secondary">
                  {tag}
                  <button
                    type="button"
                    onClick={() => setSaveTags(saveTags.filter((v) => v !== tag))}
                    className="text-flare hover:text-flare/80"
                    aria-label={`${t("cosmicQueries.history.removeTag")} ${tag}`}
                  >
                    x
                  </button>
                </span>
              ))}
              <input
                id="save-tags"
                type="text"
                value={saveTagInput}
                onChange={(e) => setSaveTagInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === ",") {
                    e.preventDefault();
                    const val = saveTagInput.trim().toLowerCase();
                    if (val && !saveTags.includes(val)) {
                      setSaveTags([...saveTags, val]);
                    }
                    setSaveTagInput("");
                  }
                }}
                placeholder={t("cosmicQueries.history.tagPlaceholder")}
                className="w-32 rounded border border-graphite bg-obsidian px-2 py-1 text-xs text-text-primary placeholder:text-text-tertiary"
              />
            </div>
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
