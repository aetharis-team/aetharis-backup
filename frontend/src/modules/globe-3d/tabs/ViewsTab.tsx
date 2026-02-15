import { useState } from "react";
import { Button, Card, LoadingSpinner } from "@/shared/components";
import SavedViewCard from "../components/SavedViewCard";
import { useViews, useCreateView, useUpdateView, useDeleteView } from "../api";
import type { CameraPosition, SavedViewResponse } from "../types";

interface ViewsTabProps {
  cameraPosition: CameraPosition | null;
  onLoadView: (view: SavedViewResponse) => void;
}

export default function ViewsTab({ cameraPosition, onLoadView }: ViewsTabProps) {
  const [viewName, setViewName] = useState("");
  const [viewDescription, setViewDescription] = useState("");

  const views = useViews();
  const createView = useCreateView();
  const updateView = useUpdateView();
  const deleteView = useDeleteView();

  function handleSave() {
    if (!cameraPosition || !viewName.trim()) return;
    createView.mutate(
      {
        name: viewName.trim(),
        description: viewDescription.trim() || undefined,
        camera_position: cameraPosition,
      },
      {
        onSuccess: () => {
          setViewName("");
          setViewDescription("");
        },
      },
    );
  }

  function handleSetDefault(view: SavedViewResponse) {
    updateView.mutate({ id: view.id, is_default: true });
  }

  function handleDelete(id: string) {
    deleteView.mutate(id);
  }

  if (views.isLoading) {
    return (
      <div className="flex justify-center py-12">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  const canSave = !!cameraPosition && viewName.trim().length > 0;

  return (
    <div className="space-y-6">
      <Card>
        <h4 className="text-sm font-semibold text-text-primary mb-3">
          Save Current View
        </h4>
        {!cameraPosition ? (
          <p className="text-sm text-text-secondary">
            Navigate on the Globe tab first to capture a camera position.
          </p>
        ) : (
          <div className="space-y-3">
            <div>
              <label htmlFor="view-name" className="block text-sm font-medium text-text-secondary mb-1">
                Name
              </label>
              <input
                id="view-name"
                type="text"
                value={viewName}
                onChange={(e) => setViewName(e.target.value)}
                maxLength={100}
                className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="view-description" className="block text-sm font-medium text-text-secondary mb-1">
                Description
              </label>
              <input
                id="view-description"
                type="text"
                value={viewDescription}
                onChange={(e) => setViewDescription(e.target.value)}
                className="w-full rounded-md border border-graphite bg-void px-3 py-2 text-sm text-text-primary focus:border-stellar focus:outline-none"
              />
            </div>
            <Button onClick={handleSave} disabled={!canSave} isLoading={createView.isPending}>
              Save View
            </Button>
          </div>
        )}
      </Card>

      <div className="space-y-4">
        <h3 className="text-sm font-semibold text-text-primary">
          Saved Views ({views.data?.length ?? 0})
        </h3>
        {(!views.data || views.data.length === 0) ? (
          <Card className="text-center text-text-secondary text-sm py-8">
            No saved views yet. Save your current globe position to create one.
          </Card>
        ) : (
          <div className="space-y-2">
            {views.data.map((view) => (
              <SavedViewCard
                key={view.id}
                view={view}
                onLoad={onLoadView}
                onDelete={handleDelete}
                onSetDefault={handleSetDefault}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
