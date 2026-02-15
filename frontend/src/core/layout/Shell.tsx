import { useCallback, useEffect, useMemo, useState } from "react";
import { Outlet } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";
import { useModuleStore } from "@/store/modules";

function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(false);
  useEffect(() => {
    const mql = window.matchMedia(query);
    setMatches(mql.matches);
    const handler = (e: MediaQueryListEvent) => setMatches(e.matches);
    mql.addEventListener("change", handler);
    return () => mql.removeEventListener("change", handler);
  }, [query]);
  return matches;
}

export default function Shell() {
  const isMedium = useMediaQuery("(min-width: 768px) and (max-width: 1023px)");
  const isSmall = useMediaQuery("(max-width: 767px)");
  const [collapsed, setCollapsed] = useState(true);

  const definitions = useModuleStore((s) => s.definitions);
  const enabledModules = useModuleStore((s) => s.enabledModules);
  const isModuleLocked = useModuleStore((s) => s.isModuleLocked);

  const modules = useMemo(
    () =>
      definitions.map((d) => ({
        name: d.name,
        displayName: d.displayName,
        locked: isModuleLocked(d.name),
        enabled: enabledModules.includes(d.name),
      })),
    [definitions, enabledModules, isModuleLocked],
  );

  useEffect(() => {
    if (isMedium || isSmall) {
      setCollapsed(true);
    }
  }, [isMedium, isSmall]);

  const handleToggle = useCallback(() => setCollapsed((c) => !c), []);

  return (
    <div className="flex h-screen bg-void" data-testid="shell">
      {isSmall && !collapsed && (
        <div
          className="fixed inset-0 z-40 bg-void/60"
          onClick={() => setCollapsed(true)}
          data-testid="sidebar-overlay"
        />
      )}
      <div className={isSmall && !collapsed ? "fixed z-50 h-full" : ""}>
        <Sidebar collapsed={collapsed} onToggle={handleToggle} modules={modules} />
      </div>
      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar />
        <main className="flex-1 overflow-auto p-6">
          <AnimatePresence mode="wait">
            <Outlet />
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
