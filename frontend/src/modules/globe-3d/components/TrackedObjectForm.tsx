import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/components";
import type { TrackedObjectCreate, TrackedObjectUpdate, TrackedObjectResponse } from "@/api/types";

interface TrackedObjectFormProps {
  editingObject?: TrackedObjectResponse | null;
  onSubmit: (data: TrackedObjectCreate | (TrackedObjectUpdate & { id: string })) => void;
  onCancel: () => void;
  isLoading?: boolean;
}

export default function TrackedObjectForm({
  editingObject,
  onSubmit,
  onCancel,
  isLoading,
}: TrackedObjectFormProps) {
  const { t } = useTranslation("modules");
  const [noradId, setNoradId] = useState(editingObject?.norad_id?.toString() ?? "");
  const [customLabel, setCustomLabel] = useState(editingObject?.custom_label ?? "");
  const [customColor, setCustomColor] = useState(editingObject?.custom_color ?? "#3B82F6");
  const [notes, setNotes] = useState(editingObject?.notes ?? "");
  const [isFavorite, setIsFavorite] = useState(editingObject?.is_favorite ?? false);

  useEffect(() => {
    setNoradId(editingObject?.norad_id?.toString() ?? "");
    setCustomLabel(editingObject?.custom_label ?? "");
    setCustomColor(editingObject?.custom_color ?? "#3B82F6");
    setNotes(editingObject?.notes ?? "");
    setIsFavorite(editingObject?.is_favorite ?? false);
  }, [editingObject]);

  const isEdit = !!editingObject;
  const parsedNoradId = parseInt(noradId, 10);
  const isValid = !isNaN(parsedNoradId) && parsedNoradId > 0;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!isValid && !isEdit) return;

    if (isEdit) {
      onSubmit({
        id: editingObject.id,
        custom_label: customLabel || undefined,
        custom_color: customColor || undefined,
        notes: notes || undefined,
        is_favorite: isFavorite,
      });
    } else {
      onSubmit({
        norad_id: parsedNoradId,
        custom_label: customLabel || undefined,
        custom_color: customColor || undefined,
        notes: notes || undefined,
        is_favorite: isFavorite,
      });
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label htmlFor="norad-id" className="block text-sm font-medium text-text-secondary mb-1">
          {t("globe3d.tracked.noradId")}
        </label>
        <input
          id="norad-id"
          type="number"
          min={1}
          value={noradId}
          onChange={(e) => setNoradId(e.target.value)}
          disabled={isEdit}
          required={!isEdit}
          className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary disabled:opacity-50 focus:border-stellar focus:outline-none"
        />
      </div>
      <div>
        <label htmlFor="custom-label" className="block text-sm font-medium text-text-secondary mb-1">
          {t("globe3d.tracked.label")}
        </label>
        <input
          id="custom-label"
          type="text"
          value={customLabel}
          onChange={(e) => setCustomLabel(e.target.value)}
          maxLength={100}
          className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
      </div>
      <div>
        <label htmlFor="custom-color" className="block text-sm font-medium text-text-secondary mb-1">
          {t("globe3d.tracked.color")}
        </label>
        <input
          id="custom-color"
          type="color"
          value={customColor}
          onChange={(e) => setCustomColor(e.target.value)}
          className="h-9 w-16 cursor-pointer rounded border border-graphite bg-void"
        />
      </div>
      <div>
        <label htmlFor="notes" className="block text-sm font-medium text-text-secondary mb-1">
          {t("globe3d.tracked.notes")}
        </label>
        <textarea
          id="notes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={2}
          className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
        />
      </div>
      <div className="flex items-center gap-2">
        <input
          id="is-favorite"
          type="checkbox"
          checked={isFavorite}
          onChange={(e) => setIsFavorite(e.target.checked)}
          className="rounded border-graphite"
        />
        <label htmlFor="is-favorite" className="text-sm text-text-secondary">
          {t("globe3d.tracked.favorite")}
        </label>
      </div>
      <div className="flex gap-2 pt-1">
        <Button type="submit" disabled={!isEdit && !isValid} isLoading={isLoading}>
          {isEdit ? t("globe3d.tracked.update") : t("globe3d.tracked.track")}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          {t("globe3d.tracked.cancel")}
        </Button>
      </div>
    </form>
  );
}
