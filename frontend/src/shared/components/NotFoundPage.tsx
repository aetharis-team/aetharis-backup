import { useNavigate } from "react-router";

export default function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4">
      <h1 className="text-6xl font-bold text-text-secondary">404</h1>
      <p className="text-lg text-text-secondary">Page not found</p>
      <button
        onClick={() => navigate("/")}
        className="rounded-md bg-accent-primary px-4 py-2 text-sm font-medium text-white hover:bg-accent-primary/80"
      >
        Back to Home
      </button>
    </div>
  );
}
