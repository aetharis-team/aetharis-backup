import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import i18next from "i18next";

interface Props {
  children: ReactNode;
  /** When true, renders full-screen fallback (root boundary). Default: false (inline). */
  fullScreen?: boolean;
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

  private handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    if (this.props.fullScreen) {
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

    return (
      <div className="flex items-center justify-center rounded-lg border border-graphite bg-slate p-8">
        <div className="text-center space-y-3">
          <h2 className="text-lg font-semibold text-text-primary">
            {i18next.t("common:errorBoundary.title")}
          </h2>
          {this.state.error && (
            <p className="text-sm text-text-secondary">{this.state.error.message}</p>
          )}
          <div className="flex items-center justify-center gap-3">
            <button
              onClick={this.handleReset}
              className="rounded bg-stellar px-4 py-2 text-sm font-semibold text-void hover:opacity-90"
            >
              {i18next.t("common:errorBoundary.retry")}
            </button>
            <button
              onClick={() => window.location.reload()}
              className="rounded border border-graphite px-4 py-2 text-sm text-frost hover:bg-graphite"
            >
              {i18next.t("common:errorBoundary.reload")}
            </button>
          </div>
        </div>
      </div>
    );
  }
}
