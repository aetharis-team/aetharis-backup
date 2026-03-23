import { StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { QueryClient, QueryClientProvider, QueryCache, MutationCache } from "@tanstack/react-query";
import { toast } from "sonner";
import App from "./App";
import "./app.css";
import i18n from "./core/i18n/i18n";
import { initErrorReporter } from "@/shared/utils/errorReporter";
import { initApiInterceptor } from "@/shared/utils/apiInterceptor";

initErrorReporter();
initApiInterceptor();

const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (_error, query) => {
      if (query.meta?.handlesError) return;
      toast.error(i18n.t("common:errors.generic"));
    },
  }),
  mutationCache: new MutationCache({
    onError: (error, _variables, _context, mutation) => {
      if (mutation.meta?.handlesError) return;
      const status = (error as { response?: { status?: number } })?.response?.status;
      if (status && status >= 500) {
        toast.error(i18n.t("common:errors.generic"));
      }
    },
  }),
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Suspense fallback={null}>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </Suspense>
  </StrictMode>,
);
