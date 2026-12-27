import { Component, type ReactNode } from "react";

import { ErrorScreen } from "./ErrorScreen";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  /** Wrapped, because `undefined` and `null` can be thrown too. */
  caught: { error: unknown } | null;
}

/**
 * The last net: an error that no route caught (a provider, the router itself) shows {@link ErrorScreen}, never a blank
 * page. Errors inside a page are caught nearer, by the router's `defaultErrorComponent`.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { caught: null };

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    return { caught: { error } };
  }

  override render(): ReactNode {
    return this.state.caught ? <ErrorScreen error={this.state.caught.error} /> : this.props.children;
  }
}
