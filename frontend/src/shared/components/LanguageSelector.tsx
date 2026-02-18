import { useState, useRef, useEffect, useCallback } from "react";
import { Globe } from "lucide-react";
import { useTranslation } from "react-i18next";

const LANGUAGES = [
  { code: "en", label: "EN" },
  { code: "fr", label: "FR" },
] as const;

export default function LanguageSelector() {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [focusIndex, setFocusIndex] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const optionRefs = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    if (open) {
      optionRefs.current[focusIndex]?.focus();
    }
  }, [open, focusIndex]);

  const handleDropdownKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setFocusIndex((i) => Math.min(LANGUAGES.length - 1, i + 1));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setFocusIndex((i) => Math.max(0, i - 1));
      }
    },
    [],
  );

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
        <div
          role="listbox"
          aria-label="Language"
          onKeyDown={handleDropdownKeyDown}
          className="absolute right-0 top-full z-50 mt-1 rounded-md border border-graphite bg-obsidian py-1 shadow-lg"
        >
          {LANGUAGES.map((lang, index) => (
            <button
              key={lang.code}
              ref={(el) => { optionRefs.current[index] = el; }}
              role="option"
              aria-selected={i18n.language?.startsWith(lang.code)}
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
