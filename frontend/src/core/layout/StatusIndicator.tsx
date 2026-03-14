import { useState, useRef, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useSystemStatus, deriveOverallHealth } from "./useSystemStatus";
import type { SystemStatus } from "./useSystemStatus";

const DOT_CLASS: Record<"ok" | "degraded" | "error" | "loading", string> = {
  ok: "bg-green-500",
  degraded: "bg-amber-400",
  error: "bg-red-500",
  loading: "bg-slate-500",
};

function ServiceRow({ label, healthy }: { label: string; healthy: boolean }) {
  return (
    <div className="flex items-center justify-between gap-4 py-1">
      <span className="text-xs text-text-secondary">{label}</span>
      <span
        className={`inline-block h-2 w-2 rounded-full ${healthy ? "bg-green-500" : "bg-red-500"}`}
      />
    </div>
  );
}

function StatusDropdown({ status }: { status: SystemStatus }) {
  const { t } = useTranslation("common");
  const overall = deriveOverallHealth(status);
  const overallLabel =
    overall === "ok"
      ? t("status.overall.ok")
      : overall === "degraded"
        ? t("status.overall.degraded")
        : t("status.overall.error");

  return (
    <div
      className="absolute right-0 top-full z-50 mt-2 w-52 rounded-lg border border-graphite bg-obsidian p-3 shadow-xl"
      data-testid="status-dropdown"
    >
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-text-secondary">
        {t("status.title")}
      </p>
      <div className="mb-2 flex items-center gap-2">
        <span
          className={`inline-block h-2 w-2 rounded-full ${DOT_CLASS[overall]}`}
        />
        <span className="text-xs text-text-primary">{overallLabel}</span>
      </div>
      <div className="border-t border-graphite pt-2">
        <ServiceRow label={t("status.services.database")} healthy={status.database} />
        <ServiceRow label={t("status.services.redis")} healthy={status.redis} />
        <ServiceRow label={t("status.services.llm")} healthy={status.llm.available} />
        {status.sources.map((s) => (
          <ServiceRow key={s.name} label={s.name} healthy={s.healthy} />
        ))}
      </div>
    </div>
  );
}

export default function StatusIndicator() {
  const { t } = useTranslation("common");
  const { data, isLoading } = useSystemStatus();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const dotState = isLoading || !data ? "loading" : deriveOverallHealth(data);

  useEffect(() => {
    if (!open) return;
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  return (
    <div ref={containerRef} className="relative" data-testid="status-indicator">
      <button
        type="button"
        aria-label={t("status.toggle")}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex h-6 w-6 items-center justify-center rounded-full hover:bg-graphite/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-stellar"
      >
        <span
          className={`inline-block h-2.5 w-2.5 rounded-full ${DOT_CLASS[dotState]}`}
          data-testid="status-dot"
          data-status={dotState}
        />
      </button>
      {open && data && <StatusDropdown status={data} />}
    </div>
  );
}
