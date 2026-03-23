import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Button, Card, LoadingSpinner } from "@/shared/components";
import TrackedObjectCard from "../components/TrackedObjectCard";
import TrackedObjectForm from "../components/TrackedObjectForm";
import { useTracked, useTrackObject, useUpdateTracked, useUntrackObject } from "../hooks";
import type { TrackedObjectCreate, TrackedObjectUpdate, TrackedObjectResponse } from "@/api/types";

export default function TrackedTab() {
  const { t } = useTranslation("modules");
  const [showForm, setShowForm] = useState(false);
  const [editingObject, setEditingObject] = useState<TrackedObjectResponse | null>(null);

  const tracked = useTracked();
  const trackObject = useTrackObject();
  const updateTracked = useUpdateTracked();
  const untrackObject = useUntrackObject();

  function handleSubmit(data: TrackedObjectCreate | (TrackedObjectUpdate & { id: string })) {
    if ("norad_id" in data && !("id" in data)) {
      trackObject.mutate(data as TrackedObjectCreate, {
        onSuccess: () => {
          setShowForm(false);
        },
      });
    } else {
      const { id, ...body } = data as TrackedObjectUpdate & { id: string };
      updateTracked.mutate({ id, ...body }, {
        onSuccess: () => {
          setEditingObject(null);
          setShowForm(false);
        },
      });
    }
  }

  function handleEdit(obj: TrackedObjectResponse) {
    setEditingObject(obj);
    setShowForm(true);
  }

  function handleDelete(id: string) {
    untrackObject.mutate(id);
  }

  function handleToggleFavorite(obj: TrackedObjectResponse) {
    updateTracked.mutate({
      id: obj.id,
      is_favorite: !obj.is_favorite,
    });
  }

  function handleCancel() {
    setShowForm(false);
    setEditingObject(null);
  }

  useEffect(() => {
    if (tracked.isError) {
      toast.error(t("globe3d.tracked.loadError"));
    }
  }, [tracked.isError, t]);

  if (tracked.isLoading) {
    return (
      <div className="flex justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (tracked.isError) {
    return (
      <div className="rounded-lg border border-alert/30 bg-alert/5 p-4 text-sm text-alert">
        {t("globe3d.tracked.loadError")}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-text-primary">
          {t("globe3d.tracked.title")} ({tracked.data?.length ?? 0})
        </h3>
        {!showForm && (
          <Button size="sm" onClick={() => setShowForm(true)}>
            {t("globe3d.tracked.trackNew")}
          </Button>
        )}
      </div>

      {showForm && (
        <Card>
          <h4 className="text-sm font-semibold text-text-primary mb-3">
            {editingObject ? t("globe3d.tracked.editTitle") : t("globe3d.tracked.trackNew")}
          </h4>
          <TrackedObjectForm
            editingObject={editingObject}
            onSubmit={handleSubmit}
            onCancel={handleCancel}
            isLoading={trackObject.isPending || updateTracked.isPending}
          />
        </Card>
      )}

      {(!tracked.data || tracked.data.length === 0) && !showForm ? (
        <Card className="text-center text-text-secondary text-sm py-8">
          {t("globe3d.tracked.empty")}
        </Card>
      ) : (
        <div className="space-y-2">
          {tracked.data?.map((obj) => (
            <TrackedObjectCard
              key={obj.id}
              object={obj}
              onEdit={handleEdit}
              onDelete={handleDelete}
              onToggleFavorite={handleToggleFavorite}
            />
          ))}
        </div>
      )}
    </div>
  );
}
