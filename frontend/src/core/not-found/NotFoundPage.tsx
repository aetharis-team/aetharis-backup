import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { Orbit } from "lucide-react";
import Button from "@/shared/components/Button";

const STARS = [
  { x: "12%", y: "18%", size: 2, opacity: 0.3, delay: "0s" },
  { x: "82%", y: "12%", size: 1.5, opacity: 0.2, delay: "1.2s" },
  { x: "22%", y: "78%", size: 1, opacity: 0.25, delay: "2.1s" },
  { x: "73%", y: "68%", size: 2, opacity: 0.15, delay: "0.6s" },
  { x: "48%", y: "8%", size: 1.5, opacity: 0.2, delay: "1.7s" },
  { x: "91%", y: "45%", size: 1, opacity: 0.3, delay: "0.3s" },
];

export default function NotFoundPage() {
  const { t } = useTranslation("common");
  const navigate = useNavigate();

  return (
    <div className="relative flex min-h-[60vh] flex-col items-center justify-center">
      {STARS.map((star, i) => (
        <div
          key={i}
          className="absolute rounded-full bg-text-primary animate-led-pulse"
          style={{
            left: star.x,
            top: star.y,
            width: star.size,
            height: star.size,
            opacity: star.opacity,
            animationDelay: star.delay,
          }}
          aria-hidden="true"
        />
      ))}

      <div className="relative mb-6 h-36 w-36">
        <div
          className="absolute inset-0 rounded-full border border-dashed border-graphite animate-[spin_25s_linear_infinite]"
          aria-hidden="true"
        />
        <div className="absolute inset-0 flex items-center justify-center">
          <Orbit
            className="h-12 w-12 text-stellar"
            style={{ filter: "drop-shadow(0 0 8px rgba(227, 165, 71, 0.4))" }}
          />
        </div>
      </div>

      <div
        className="font-data text-7xl font-semibold tracking-[0.2em] text-stellar/70"
        aria-hidden="true"
      >
        404
      </div>

      <h1 className="mt-4 font-display text-xl font-bold text-text-primary">
        {t("notFound.title")}
      </h1>
      <p className="mt-2 max-w-sm text-center text-text-secondary">
        {t("notFound.message")}
      </p>

      <Button onClick={() => void navigate("/")} className="mt-8">
        {t("notFound.backHome")}
      </Button>
    </div>
  );
}
