import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorBoundaryState {
  hasError: boolean;
  isChunkError: boolean;
}

function detectChunkError(error: Error): boolean {
  const msg = error.message || '';
  return (
    msg.includes('Failed to fetch dynamically imported module') ||
    msg.includes('Importing a module script failed') ||
    msg.includes('Loading chunk') ||
    msg.includes('error loading dynamically imported module') ||
    error.name === 'ChunkLoadError'
  );
}

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, isChunkError: false };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, isChunkError: detectChunkError(error) };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    // Keep technical details in console only; never expose stack traces in the UI.
    console.error('SupplyChainIQ UI boundary caught error:', error, info.componentStack);
  }

  private handleReload = () => {
    window.location.reload();
  };

  private handleReset = () => {
    this.setState({ hasError: false, isChunkError: false });
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div
        role="alert"
        className="mx-auto my-8 max-w-lg rounded-xl border border-amber-200 bg-amber-50 p-6 text-center text-amber-950 shadow-sm"
      >
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-white ring-1 ring-amber-200">
          <AlertTriangle className="h-5 w-5 text-amber-700" />
        </div>
        <h2 className="mt-3 text-base font-semibold text-[#37441E]">
          {this.state.isChunkError
            ? 'Application Updated — Reload Required'
            : 'Something went wrong loading this view'}
        </h2>
        <p className="mt-1.5 text-xs leading-relaxed text-amber-900">
          {this.state.isChunkError
            ? 'A newer version of SupplyChainIQ was deployed while this tab was open. Reloading fetches the latest page assets.'
            : 'This page encountered an unexpected issue. You can try again or reload the page.'}
        </p>
        <div className="mt-4 flex justify-center gap-2">
          {!this.state.isChunkError && (
            <button
              type="button"
              onClick={this.handleReset}
              className="rounded-lg border border-amber-300 bg-white px-3.5 py-2 text-xs font-medium text-amber-900 hover:bg-amber-100"
            >
              Try Again
            </button>
          )}
          <button
            type="button"
            onClick={this.handleReload}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#37441E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#2B3517]"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Reload Page
          </button>
        </div>
      </div>
    );
  }
}
