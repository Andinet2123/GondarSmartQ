import { Link } from 'react-router-dom'
import { CalendarSearch, Shield, UserCheck, Users } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { PageHeader } from '../components/PageHeader'

export function PatientsPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'ADMIN'

  return (
    <div>
      <PageHeader
        title="Patient Lookup & Onboarding"
        description="Current backend authorization boundaries and available staff workflows"
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Patients' }]}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center gap-2.5">
            <Users className="h-5 w-5 text-slate-700" />
            <h2 className="text-base font-semibold text-slate-900">
              Backend Limitation: Dedicated Staff Patient Directory NOT IMPLEMENTED
            </h2>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            The system user directory endpoint (<code>GET /api/v1/admin/users</code>) is
            strictly restricted to the <strong>ADMIN</strong> role, and no front-desk
            staff patient-creation or medical-chart endpoint exists in Phase 2.
          </p>
          <p className="mt-2 text-sm text-slate-600">
            To preserve strict RBAC isolation and avoid exposing admin APIs or fabricating
            records, <code>STAFF</code> and <code>PROVIDER</code> users cannot browse all
            registered patient accounts from this screen.
          </p>

          <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
            <p className="font-semibold text-slate-900">Required Backend Enhancements</p>
            <ul className="mt-1.5 list-disc space-y-1 pl-4">
              <li>
                Facility-scoped staff patient search endpoint (e.g.{' '}
                <code>GET /api/v1/staff/patients?phone=...</code>).
              </li>
              <li>
                Staff-assisted walk-in patient account creation endpoint for patients without
                a smartphone.
              </li>
            </ul>
          </div>
        </section>

        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">
            Available Workflows Today
          </h2>

          <div className="rounded-lg border border-slate-200 p-4">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <CalendarSearch className="h-4 w-4 text-emerald-800" />
              <span className="text-sm">Find Booked Patient by Appointment Reference</span>
            </div>
            <p className="mt-1 text-xs text-slate-600">
              Search appointments by booking reference (<code>GSQ-...</code>) and check in
              arriving patients atomically.
            </p>
            <Link
              to="/appointments"
              className="mt-3 inline-flex text-xs font-semibold text-emerald-800 hover:underline"
            >
              Go to Appointments &rarr;
            </Link>
          </div>

          <div className="rounded-lg border border-slate-200 p-4">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <UserCheck className="h-4 w-4 text-emerald-800" />
              <span className="text-sm">Register Walk-In by Phone Number</span>
            </div>
            <p className="mt-1 text-xs text-slate-600">
              Add an already-registered patient account into an assigned facility queue
              using their phone number (<code>POST /api/v1/staff/queue/walk-ins</code>).
            </p>
            <Link
              to="/queue"
              className="mt-3 inline-flex text-xs font-semibold text-emerald-800 hover:underline"
            >
              Go to Queue Management &rarr;
            </Link>
          </div>

          {isAdmin && (
            <div className="rounded-lg border border-slate-900 bg-slate-900 p-4 text-white">
              <div className="flex items-center gap-2 font-semibold">
                <Shield className="h-4 w-4 text-emerald-400" />
                <span className="text-sm">Administrator Directory Access</span>
              </div>
              <p className="mt-1 text-xs text-slate-300">
                As an ADMIN, you can inspect and manage all accounts (filtered by{' '}
                <code>PATIENT</code>, <code>STAFF</code>, <code>PROVIDER</code>) in Users &amp;
                Staff Assignments.
              </p>
              <Link
                to="/admin/users"
                className="mt-3 inline-flex text-xs font-semibold text-emerald-300 hover:underline"
              >
                Open Users &amp; Staff &rarr;
              </Link>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
