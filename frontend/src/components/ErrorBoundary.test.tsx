import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ErrorBoundary from './ErrorBoundary'

function MaybeThrow({ shouldThrow }: { shouldThrow: boolean }) {
  if (shouldThrow) {
    throw new Error('Chunk load failed')
  }

  return <div>Recovered view</div>
}

describe('ErrorBoundary', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders fallback UI on error and recovers when clicking Try again', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const state = { shouldThrow: true }

    function ConditionalChild() {
      return <MaybeThrow shouldThrow={state.shouldThrow} />
    }

    render(
      <ErrorBoundary>
        <ConditionalChild />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toBeInTheDocument()
    expect(screen.getByText('Unable to display this page')).toBeInTheDocument()
    expect(screen.getByText('Chunk load failed')).toBeInTheDocument()

    state.shouldThrow = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(screen.getByText('Recovered view')).toBeInTheDocument()
  })

  it('resets error state when remounted with a new key', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})

    const { rerender } = render(
      <ErrorBoundary key="/traffic">
        <MaybeThrow shouldThrow={true} />
      </ErrorBoundary>,
    )

    expect(screen.getByRole('alert')).toBeInTheDocument()

    rerender(
      <ErrorBoundary key="/devices">
        <MaybeThrow shouldThrow={false} />
      </ErrorBoundary>,
    )

    expect(screen.getByText('Recovered view')).toBeInTheDocument()
  })
})
