import { useCallback, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { useTranslation } from "react-i18next";
import {
  Telescope,
  ChevronLeft,
  ChevronRight,
  Home,
  LogOut,
  Lock,
  Shield,
  Settings,
  BookOpen,
  Sigma,
} from "lucide-react";
import { motion } from "motion/react";
import { useAuthStore } from "@/store/auth";
import { useKeyboard } from "@/shared/hooks/useKeyboard";
import { MODULE_ICONS } from "@/shared/constants/moduleIcons";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
  modules: Array<{
    name: string;
    displayName: string;
    locked: boolean;
    enabled: boolean;
  }>;
}

export default function Sidebar({ collapsed, onToggle, modules }: SidebarProps) {
  const { t } = useTranslation("common");
  const location = useLocation();
  const navigate = useNavigate();
  const logout = useAuthStore((s) => s.logout);
  const userEmail = useAuthStore((s) => s.user?.email);
  const isAdmin = useAuthStore((s) => s.isAdmin);
  const [hoveredModule, setHoveredModule] = useState<string | null>(null);

  const apiDocsUrl = (() => {
    const base = import.meta.env.VITE_API_BASE_URL as string | undefined;
    if (base) {
      return base.replace(/\/api\/v1\/?$/, "") + "/docs";
    }
    return "/docs";
  })();

  const handleToggle = useCallback(() => onToggle(), [onToggle]);
  useKeyboard("[", handleToggle);

  return (
    <motion.aside
      data-testid="sidebar"
      animate={{ width: collapsed ? 64 : 260 }}
      transition={{ duration: 0.3, ease: "easeInOut" }}
      className="flex h-full flex-col border-r border-graphite bg-obsidian"
    >
      {/* Toggle button */}
      <div className="flex h-14 items-center justify-end px-3">
        <button
          onClick={onToggle}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="rounded p-1 text-text-tertiary hover:bg-slate hover:text-text-secondary"
        >
          {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
      </div>

      {/* Module navigation */}
      <nav className="flex-1 space-y-1 px-2">
        {/* Home link */}
        <button
          onClick={() => navigate("/")}
          aria-label={t("nav.home")}
          className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
            location.pathname === "/"
              ? "bg-stellar/10 text-stellar"
              : "text-text-secondary hover:bg-slate hover:text-text-primary"
          }`}
        >
          <Home size={20} />
          {!collapsed && <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }}>{t("nav.home")}</motion.span>}
        </button>

        {modules.map((mod) => {
          const Icon = MODULE_ICONS[mod.name] ?? Telescope;
          const isActive = location.pathname.startsWith(`/modules/${mod.name.replace(/_/g, "-")}`);
          const isHovered = hoveredModule === mod.name;

          return (
            <button
              key={mod.name}
              onClick={() => {
                if (!mod.locked) {
                  navigate(`/modules/${mod.name.replace(/_/g, "-")}`);
                }
              }}
              onMouseEnter={() => setHoveredModule(mod.name)}
              onMouseLeave={() => setHoveredModule(null)}
              disabled={mod.locked}
              aria-label={mod.displayName}
              className={`relative flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
                isActive
                  ? "bg-stellar/10 text-stellar"
                  : mod.locked
                    ? "cursor-not-allowed text-text-tertiary"
                    : "text-text-secondary hover:bg-slate hover:text-text-primary"
              }`}
            >
              <span className="relative flex-shrink-0">
                <Icon size={20} />
                {mod.enabled && !mod.locked && (
                  <span
                    className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-emission animate-led-pulse"
                    aria-label="Active"
                  />
                )}
              </span>
              {!collapsed && (
                <motion.span
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="truncate"
                >
                  {mod.displayName}
                  {mod.locked && (
                    <Lock size={12} className="ml-1 inline-block" aria-label="Premium" />
                  )}
                </motion.span>
              )}
              {collapsed && isHovered && (
                <div className="absolute left-16 z-50 whitespace-nowrap rounded bg-slate px-2 py-1 text-xs text-text-primary shadow-lg">
                  {mod.displayName}
                  {mod.locked && " (Premium)"}
                </div>
              )}
            </button>
          );
        })}
      </nav>

      {/* Settings link */}
      <div className="border-t border-graphite px-2 pt-2">
        <button
          onClick={() => navigate("/settings")}
          aria-label={t("nav.settings")}
          className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
            location.pathname.startsWith("/settings")
              ? "bg-stellar/10 text-stellar"
              : "text-text-secondary hover:bg-slate hover:text-text-primary"
          }`}
        >
          <Settings size={20} />
          {!collapsed && <span>{t("nav.settings")}</span>}
        </button>
      </div>

      {/* API Docs link (dev only) */}
      {import.meta.env.DEV && (
        <div className="px-2">
          <a
            href={apiDocsUrl}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={t("nav.apiDocs")}
            className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm text-text-secondary transition-colors hover:bg-slate hover:text-text-primary"
          >
            <BookOpen size={20} />
            {!collapsed && <span>{t("nav.apiDocs")}</span>}
          </a>
        </div>
      )}

      {/* Admin links */}
      {isAdmin && (
        <div className="space-y-1 px-2">
          <button
            onClick={() => navigate("/modules/formulas")}
            aria-label={t("nav.formulas", "Formulas")}
            className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              location.pathname.startsWith("/modules/formulas")
                ? "bg-stellar/10 text-stellar"
                : "text-text-secondary hover:bg-slate hover:text-text-primary"
            }`}
          >
            <Sigma size={20} />
            {!collapsed && <span>{t("nav.formulas", "Formulas")}</span>}
          </button>
          <button
            onClick={() => navigate("/admin")}
            aria-label={t("nav.admin")}
            className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              location.pathname.startsWith("/admin")
                ? "bg-stellar/10 text-stellar"
                : "text-text-secondary hover:bg-slate hover:text-text-primary"
            }`}
          >
            <Shield size={20} />
            {!collapsed && <span>{t("nav.admin")}</span>}
          </button>
        </div>
      )}

      {/* User section */}
      <div className="border-t border-graphite p-3">
        {!collapsed && (
          <p className="mb-2 truncate text-xs text-text-tertiary">{userEmail}</p>
        )}
        <button
          onClick={() => void logout()}
          aria-label={t("nav.logout")}
          className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm text-text-secondary hover:bg-slate hover:text-flare"
        >
          <LogOut size={16} />
          {!collapsed && <span>{t("nav.logout")}</span>}
        </button>
      </div>
    </motion.aside>
  );
}
