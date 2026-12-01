import type { ReactNode } from 'react'
import { EmptyState, ErrorState, LoadingSkeleton } from './StatePanels'

export interface TableColumn<T> {
  key: string
  header: string
  className?: string
  render: (row: T) => ReactNode
}

interface DataTableProps<T> {
  columns: TableColumn<T>[]
  data: T[]
  getRowKey: (row: T) => string
  isLoading?: boolean
  errorMessage?: string | null
  onRetry?: () => void
  emptyTitle?: string
  emptyDescription?: string
}

export function DataTable<T>({
  columns,
  data,
  getRowKey,
  isLoading = false,
  errorMessage = null,
  onRetry,
  emptyTitle = 'No records found',
  emptyDescription = 'Try adjusting filters or check back once clinic activity starts.',
}: DataTableProps<T>) {
  if (isLoading) {
    return <LoadingSkeleton rows={5} />
  }

  if (errorMessage) {
    return <ErrorState message={errorMessage} onRetry={onRetry} />
  }

  if (data.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
          <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-600 uppercase">
            <tr>
              {columns.map((col) => (
                <th key={col.key} scope="col" className={`px-4 py-3 ${col.className ?? ''}`}>
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white text-slate-800">
            {data.map((row) => (
              <tr key={getRowKey(row)} className="hover:bg-slate-50/70">
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3 align-top ${col.className ?? ''}`}>
                    {col.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
