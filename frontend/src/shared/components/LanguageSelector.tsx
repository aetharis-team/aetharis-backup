import { useState, useRef, useEffect } from "react";
import { Globe } from "lucide-react";
import { useTranslation } from "react-i18next";

const LANGUAGES = [
  { code: "en", label: "EN" },
  { code: "fr", label: "FR" },
] as const;

export default function LanguageSelector() {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
    <div ref={ref} className="relative" data-testid="language-selector">
      <button
        onClick={() => setOpen((v) => !v)}
        aria-label="Change language"
        className="flex items-center gap-1 rounded p-1.5 text-text-secondary hover:bg-slate hover:text-text-primary"
      >
        <Globe size={16} />
        <span className="text-xs font-medium uppercase">
          {i18n.language?.substring(0, 2) ?? "en"}
        </span>
      </button>
      {open && (
        <div className="absolute right-0 top-full z-50 mt-1 rounded-md border border-graphite bg-obsidian py-1 shadow-lg">
          {LANGUAGES.map((lang) => (
            <button
              key={lang.code}
              onClick={() => {
                i18n.changeLanguage(lang.code);
                setOpen(false);
              }}
              className={`block w-full px-4 py-1.5 text-left text-sm ${
                i18n.language?.startsWith(lang.code)
                  ? "text-stellar"
                  : "text-text-secondary hover:bg-slate hover:text-text-primary"
              }`}
            >
              {lang.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
