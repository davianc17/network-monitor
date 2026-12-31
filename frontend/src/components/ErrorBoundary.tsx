import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertCircle } from 'lucide-react'

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  message: string | null
}

export default class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = {
    hasError: false,
    message: null,
  }

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    const message =
      error instanceof Error && error.message
        ? error.message
        : 'An unexpected rendering error occurred.'

    return {
      hasError: true,
      message,
    }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled UI error:', error, info.componentStack)
  }

  private handleReset = () => {
    this.setState({
      hasError: false,
      message: null,
    })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          className="panel flex flex-col items-start gap-4"
          role="alert"
        >
          <div className="flex items-center gap-3 text-red-700">
            <AlertCircle size={20} aria-hidden="true" />
            <h2 className="text-lg font-bold text-brand-900">
              Unable to display this page
            </h2>
          </div>

          <p className="text-sm text-slate-600">
            {this.state.message ?? 'An unexpected error occurred while rendering this view.'}
          </p>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              className="primary-button"
              onClick={this.handleReset}
            >
              Try again
            </button>

            <button
              type="button"
              className="field font-medium text-slate-700 hover:bg-slate-50"
              onClick={() => window.location.reload()}
            >
              Reload page
            </button>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
