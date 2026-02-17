import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import i18next from "i18next";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("[ErrorBoundary]", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-obsidian">
          <div className="text-center space-y-4">
            <h1 className="text-2xl font-bold text-white">
              {i18next.t("common:errorBoundary.title")}
            </h1>
            {this.state.error && (
              <p className="text-sm text-zinc-400">{this.state.error.message}</p>
            )}
            <button
              onClick={() => window.location.reload()}
              className="rounded bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-500"
            >
              {i18next.t("common:errorBoundary.reload")}
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
