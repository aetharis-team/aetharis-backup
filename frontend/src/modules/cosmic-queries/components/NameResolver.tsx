import { useState, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useResolveObject } from "../hooks";
import { Button } from "@/shared/components";

interface NameResolverProps {
  onResolved: (ra: number, dec: number) => void;
}

export default function NameResolver({ onResolved }: NameResolverProps) {
  const { t } = useTranslation("modules");
  const [objectName, setObjectName] = useState("");
  const [triggerName, setTriggerName] = useState("");
  const [enabled, setEnabled] = useState(false);

  const { data, isLoading, isError } = useResolveObject(triggerName, enabled);

  const handleResolve = useCallback(() => {
    if (!objectName.trim()) return;
    setTriggerName(objectName.trim());
    setEnabled(true);
  }, [objectName]);

  // Notify parent when data arrives
  useEffect(() => {
    if (data && enabled) {
      onResolved(data.ra, data.dec);
      setEnabled(false);
    }
  }, [data, enabled, onResolved]);

  return (
    <div className="flex items-end gap-3">
      <div className="flex-1">
        <label htmlFor="name-resolver" className="mb-1 block text-sm text-text-secondary">
          {t("cosmicQueries.nameResolver.label")}
        </label>
        <input
          id="name-resolver"
          type="text"
          value={objectName}
          onChange={(e) => setObjectName(e.target.value)}
          placeholder={t("cosmicQueries.nameResolver.placeholder")}
          onKeyDown={(e) => {
            if (e.key === "Enter") handleResolve();
          }}
          className="w-full rounded border border-graphite bg-slate px-3 py-2 text-sm text-text-primary placeholder:text-text-tertiary focus:border-stellar focus:outline-none"
        />
      </div>
      <Button
        size="md"
        onClick={handleResolve}
        isLoading={isLoading}
        disabled={!objectName.trim()}
      >
        {t("cosmicQueries.nameResolver.resolve")}
      </Button>
      {isError && (
        <p className="self-center text-xs text-flare" role="alert">
          {t("cosmicQueries.nameResolver.notFound")}
        </p>
      )}
    </div>
  );
}
