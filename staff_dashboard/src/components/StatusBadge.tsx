import type {
  AppointmentStatus,
  QueuePriority,
  QueueStatus,
  ServiceType,
  UserRole,
} from '../types/api'

const QUEUE_STATUS_STYLES: Record<QueueStatus, string> = {
  WAITING: 'bg-amber-50 text-amber-800 border-amber-200',
  CALLED: 'bg-sky-50 text-sky-800 border-sky-200',
  IN_SERVICE: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  COMPLETED: 'bg-slate-100 text-slate-700 border-slate-200',
  SKIPPED: 'bg-orange-50 text-orange-800 border-orange-200',
  CANCELLED: 'bg-red-50 text-red-700 border-red-200',
}

const PRIORITY_STYLES: Record<QueuePriority, string> = {
  NORMAL: 'bg-slate-100 text-slate-700 border-slate-200',
  PRIORITY: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  EMERGENCY: 'bg-red-100 text-red-900 border-red-300 font-semibold',
}

const APPOINTMENT_STATUS_STYLES: Record<AppointmentStatus, string> = {
  BOOKED: 'bg-slate-100 text-slate-800 border-slate-200',
  CONFIRMED: 'bg-sky-50 text-sky-800 border-sky-200',
  CHECKED_IN: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  COMPLETED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  CANCELLED: 'bg-red-50 text-red-700 border-red-200',
  NO_SHOW: 'bg-orange-50 text-orange-800 border-orange-200',
}

const SERVICE_TYPE_STYLES: Record<ServiceType, string> = {
  GENERAL: 'bg-slate-100 text-slate-700 border-slate-200',
  PEDIATRIC: 'bg-teal-50 text-teal-800 border-teal-200',
  MATERNITY: 'bg-violet-50 text-violet-800 border-violet-200',
  EMERGENCY: 'bg-red-100 text-red-900 border-red-300 font-semibold',
}

export function QueueStatusBadge({ status }: { status: QueueStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${QUEUE_STATUS_STYLES[status]}`}
    >
      {status.replace('_', ' ')}
    </span>
  )
}

export function QueuePriorityBadge({ priority }: { priority: QueuePriority }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${PRIORITY_STYLES[priority]}`}
    >
      {priority}
    </span>
  )
}

export function AppointmentStatusBadge({ status }: { status: AppointmentStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${APPOINTMENT_STATUS_STYLES[status]}`}
    >
      {status.replace('_', ' ')}
    </span>
  )
}

export function ServiceTypeBadge({ serviceType }: { serviceType: ServiceType }) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${SERVICE_TYPE_STYLES[serviceType]}`}
    >
      {serviceType}
    </span>
  )
}

export function RoleBadge({ role }: { role: UserRole }) {
  return (
    <span className="inline-flex items-center rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-900">
      {role}
    </span>
  )
}
