import { useTranslation } from "react-i18next";
import { Card, Button, Badge } from "@/shared/components";
import type { SavedViewResponse } from "@/api/types";

interface SavedViewCardProps {
  view: SavedViewResponse;
  onLoad: (view: SavedViewResponse) => void;
  onDelete: (id: string) => void;
  onSetDefault?: (view: SavedViewResponse) => void;
}

export default function SavedViewCard({
  view,
  onLoad,
  onDelete,
  onSetDefault,
}: SavedViewCardProps) {
  const { t } = useTranslation("modules");
  const createdDate = new Date(view.created_at).toLocaleDateString();

  return (
    <Card hoverable>
      <div className="flex items-start justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-semibold text-text-primary truncate">
              {view.name}
            </h4>
            {view.is_default && <Badge variant="success" size="sm">{t("globe3d.views.default")}</Badge>}
          </div>
          {view.description && (
            <p className="text-xs text-text-secondary mt-0.5 line-clamp-2">
              {view.description}
            </p>
          )}
          <p className="text-xs text-text-secondary mt-1">
            {t("globe3d.views.created")} {createdDate}
          </p>
        </div>
        <div className="flex gap-1 ml-2 shrink-0">
          <Button variant="primary" size="sm" onClick={() => onLoad(view)}>
            {t("globe3d.views.load")}
          </Button>
          {onSetDefault && !view.is_default && (
            <Button variant="ghost" size="sm" onClick={() => onSetDefault(view)}>
              {t("globe3d.views.setDefault")}
            </Button>
          )}
          <Button variant="danger" size="sm" onClick={() => onDelete(view.id)}>
            {t("globe3d.views.delete")}
          </Button>
        </div>
      </div>
    </Card>
  );
}
