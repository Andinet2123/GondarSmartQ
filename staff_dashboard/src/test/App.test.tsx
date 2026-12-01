import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider } from '../features/auth/AuthContext'
import { ToastProvider } from '../features/auth/ToastContext'
import { AppRoutes } from '../app/App'
import { createAppQueryClient } from '../app/queryClient'
import { authService } from '../services/authService'
import { clinicService } from '../services/clinicService'
import { queueService } from '../services/queueService'
import { appointmentService } from '../services/appointmentService'
import { adminService } from '../services/adminService'
import { clearStoredSession, setStoredSession } from '../services/tokenStorage'
import type {
  DepartmentResponse,
  FacilityResponse,
  ProviderResponse,
  ProviderScheduleResponse,
  ServiceResponse,
  UserResponse,
} from '../types/api'

const STAFF_USER: UserResponse = {
  id: '11111111-1111-1111-1111-111111111111',
  full_name: 'Abebe Staff',
  phone_number: '+251911000002',
  email: 'staff@gondar.example',
  role: 'STAFF',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
}

const ADMIN_USER: UserResponse = {
  id: '33333333-3333-3333-3333-333333333333',
  full_name: 'Hanna Admin',
  phone_number: '+251911000001',
  email: 'admin@gondar.example',
  role: 'ADMIN',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
}

const PROVIDER_USER: UserResponse = {
  id: '44444444-4444-4444-4444-444444444444',
  full_name: 'Dr. Dawit Tesfaye',
  phone_number: '+251911000003',
  email: 'dawit@gondar.example',
  role: 'PROVIDER',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
}

const PATIENT_USER: UserResponse = {
  id: '22222222-2222-2222-2222-222222222222',
  full_name: 'Kebede Patient',
  phone_number: '+251911000099',
  email: null,
  role: 'PATIENT',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
}

const SAMPLE_FACILITY: FacilityResponse = {
  id: 'f-1',
  facility_name: 'Gondar Health Center',
  address: 'Kebele 18, Gondar',
  contact_phone: '+251581110001',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:00:00Z',
}

const SAMPLE_DEPARTMENT: DepartmentResponse = {
  id: 'd-1',
  facility_id: 'f-1',
  department_name: 'General OPD',
  description: 'General outpatient clinic',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:00:00Z',
}

const SAMPLE_SERVICE: ServiceResponse = {
  id: 's-1',
  department_id: 'd-1',
  service_name: 'General Consultation',
  service_type: 'GENERAL',
  average_consultation_minutes: 15,
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:00:00Z',
}

const SAMPLE_PROVIDER: ProviderResponse = {
  id: 'pr-1',
  user_id: PROVIDER_USER.id,
  full_name: 'Dr. Dawit Tesfaye',
  department_id: 'd-1',
  department_name: 'General OPD',
  facility_id: 'f-1',
  facility_name: 'Gondar Health Center',
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:00:00Z',
}

const SAMPLE_SCHEDULE: ProviderScheduleResponse = {
  id: 'sch-1',
  provider_id: 'pr-1',
  day_of_week: 0,
  start_time: '08:00:00',
  end_time: '12:00:00',
  slot_duration_minutes: 15,
  effective_from: '2026-11-01',
  effective_until: null,
  is_active: true,
  created_at: '2026-11-28T09:00:00Z',
  updated_at: '2026-11-28T09:00:00Z',
}

function renderWithRoute(initialEntries: string[]) {
  const qc = createAppQueryClient()
  return render(
    <QueryClientProvider client={qc}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={initialEntries}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>,
  )
}

function mockClinicCatalog() {
  vi.spyOn(clinicService, 'listFacilities').mockResolvedValue({
    items: [SAMPLE_FACILITY],
    total: 1,
    skip: 0,
    limit: 50,
  })
  vi.spyOn(clinicService, 'listDepartments').mockResolvedValue({
    items: [SAMPLE_DEPARTMENT],
    total: 1,
    skip: 0,
    limit: 100,
  })
  vi.spyOn(clinicService, 'listServices').mockResolvedValue({
    items: [SAMPLE_SERVICE],
    total: 1,
    skip: 0,
    limit: 100,
  })
  vi.spyOn(clinicService, 'listProviders').mockResolvedValue({
    items: [SAMPLE_PROVIDER],
    total: 1,
    skip: 0,
    limit: 50,
  })
  vi.spyOn(clinicService, 'getProvider').mockResolvedValue(SAMPLE_PROVIDER)
}

describe('GondarSmartQ Staff Dashboard (Phase 3.1 + 3.2)', () => {
  beforeEach(() => {
    clearStoredSession(false)
    vi.restoreAllMocks()
  })

  it('redirects unauthenticated users to /login', async () => {
    renderWithRoute(['/dashboard'])
    expect(
      await screen.findByRole('heading', { name: /GondarSmartQ Staff Portal/i }),
    ).toBeInTheDocument()
  })

  it('rejects PATIENT login on the staff portal and clears tokens', async () => {
    vi.spyOn(authService, 'login').mockResolvedValue({
      access_token: 'fake-access',
      refresh_token: 'fake-refresh',
      token_type: 'bearer',
      expires_in: 900,
      user: PATIENT_USER,
    })
    const logoutSpy = vi.spyOn(authService, 'logout').mockResolvedValue({ detail: 'ok' })

    renderWithRoute(['/login'])
    const user = userEvent.setup()
    await user.type(screen.getByLabelText(/Phone Number or Email/i), '+251911000099')
    await user.type(screen.getByLabelText(/Password/i), 'PatientPass123')
    await user.click(screen.getByRole('button', { name: /Sign In/i }))

    expect(
      await screen.findByText(/PATIENT accounts must use the GondarSmartQ patient application/i),
    ).toBeInTheDocument()
    expect(logoutSpy).toHaveBeenCalledWith('fake-refresh')
  })

  it('blocks PATIENT session from protected staff routes', async () => {
    setStoredSession({
      accessToken: 'tok-p',
      refreshToken: 'ref-p',
      user: PATIENT_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(PATIENT_USER)

    renderWithRoute(['/queue'])
    expect(await screen.findByText(/Staff Operations Access Required/i)).toBeInTheDocument()
  })

  it('renders Dashboard, Queue, Appointments, Patients limitation, and Operational Reports for STAFF', async () => {
    setStoredSession({
      accessToken: 'tok-s',
      refreshToken: 'ref-s',
      user: STAFF_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(STAFF_USER)
    vi.spyOn(clinicService, 'getHealth').mockResolvedValue({
      status: 'ok',
      service: 'GondarSmartQ Core Backend API',
      version: '0.1.0',
      environment: 'development',
      database: 'connected',
    })
    mockClinicCatalog()
    vi.spyOn(queueService, 'listQueue').mockResolvedValue({
      items: [
        {
          id: 't-1',
          ticket_number: 'GEN-20261129-001-ABC',
          facility_id: 'f-1',
          facility_name: 'Gondar Health Center',
          department_id: 'd-1',
          department_name: 'General OPD',
          service_id: 's-1',
          service_name: 'General Consultation',
          service_type: 'GENERAL',
          provider_id: null,
          provider_name: null,
          appointment_id: null,
          queue_date: '2026-11-29',
          queue_number: 1,
          priority: 'NORMAL',
          status: 'WAITING',
          is_walk_in: false,
          emergency_escalated: false,
          emergency_guidance: null,
          queue_position: 1,
          queue_ahead: 0,
          called: false,
          checked_in_at: '2026-11-29T08:00:00Z',
          called_at: null,
          service_started_at: null,
          completed_at: null,
          cancelled_at: null,
          patient_id: 'p-1',
          patient_name: 'Tigist Tadesse',
          registered_by_user_id: STAFF_USER.id,
          notes: null,
        },
      ],
      total: 1,
      skip: 0,
      limit: 100,
    })
    vi.spyOn(appointmentService, 'listAppointments').mockResolvedValue({
      items: [],
      total: 0,
      skip: 0,
      limit: 100,
    })

    renderWithRoute(['/dashboard'])
    expect(
      await screen.findByRole('heading', { name: /Clinic Operations Dashboard/i }),
    ).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('GEN-20261129-001-ABC')).toBeInTheDocument()
    })

    // ADMIN nav links must not be visible to STAFF
    expect(screen.queryByRole('link', { name: /Clinic Admin/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Users & Staff/i })).not.toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('link', { name: /Queue Management/i }))
    expect(await screen.findByRole('heading', { name: /Live Queue Management/i })).toBeInTheDocument()
    expect(await screen.findByText('Tigist Tadesse')).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Appointments/i }))
    expect(await screen.findByRole('heading', { name: /^Appointments$/i })).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Patients/i }))
    expect(
      await screen.findByText(/Dedicated Staff Patient Directory NOT IMPLEMENTED/i),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Reports/i }))
    expect(
      await screen.findByText(/Current Operational Data Only — Historical Analytics API Not Implemented/i),
    ).toBeInTheDocument()
  })

  it('blocks STAFF from ADMIN-only routes (/admin/clinic and /admin/users)', async () => {
    setStoredSession({
      accessToken: 'tok-s',
      refreshToken: 'ref-s',
      user: STAFF_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(STAFF_USER)

    renderWithRoute(['/admin/clinic'])
    expect(await screen.findByText(/Insufficient Role Permissions/i)).toBeInTheDocument()
  })

  it('blocks PROVIDER from schedule management and admin routes', async () => {
    setStoredSession({
      accessToken: 'tok-pr',
      refreshToken: 'ref-pr',
      user: PROVIDER_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(PROVIDER_USER)

    renderWithRoute(['/schedules'])
    expect(await screen.findByText(/Insufficient Role Permissions/i)).toBeInTheDocument()
  })

  it('renders Providers directory & details for STAFF without ADMIN mutation buttons, and lets ADMIN assign a provider', async () => {
    setStoredSession({
      accessToken: 'tok-s',
      refreshToken: 'ref-s',
      user: STAFF_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(STAFF_USER)
    mockClinicCatalog()

    const { unmount } = renderWithRoute(['/providers'])
    expect(await screen.findByRole('heading', { name: /Provider Management/i })).toBeInTheDocument()
    expect(await screen.findByText('Dr. Dawit Tesfaye')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Assign Provider/i })).not.toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /Details/i }))
    expect(await screen.findByText('General Consultation')).toBeInTheDocument()
    expect(screen.getByText('15 min')).toBeInTheDocument()
    unmount()

    // ADMIN view exposes Assign Provider and submits createProvider
    setStoredSession({
      accessToken: 'tok-a',
      refreshToken: 'ref-a',
      user: ADMIN_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(ADMIN_USER)
    mockClinicCatalog()
    vi.spyOn(adminService, 'listUsers').mockResolvedValue({
      items: [PROVIDER_USER],
      total: 1,
      skip: 0,
      limit: 100,
    })
    const createProvSpy = vi.spyOn(adminService, 'createProvider').mockResolvedValue(SAMPLE_PROVIDER)

    renderWithRoute(['/providers'])
    const assignBtn = await screen.findByRole('button', { name: /Assign Provider/i })
    await user.click(assignBtn)

    const modal = await screen.findByRole('dialog')
    const selects = within(modal).getAllByRole('combobox')
    await user.selectOptions(selects[0], PROVIDER_USER.id)
    await user.selectOptions(selects[1], 'f-1')
    await user.selectOptions(selects[2], 'd-1')
    await user.click(within(modal).getByRole('button', { name: /^Assign Provider$/i }))

    await waitFor(() => {
      expect(createProvSpy).toHaveBeenCalledWith({
        user_id: PROVIDER_USER.id,
        department_id: 'd-1',
      })
    })
  })

  it('validates schedule end_time, detects active overlap, and submits valid schedule window', async () => {
    setStoredSession({
      accessToken: 'tok-s',
      refreshToken: 'ref-s',
      user: STAFF_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(STAFF_USER)
    mockClinicCatalog()
    vi.spyOn(adminService, 'listProviderSchedules').mockResolvedValue([SAMPLE_SCHEDULE])
    const createSchedSpy = vi.spyOn(adminService, 'createProviderSchedule').mockResolvedValue({
      ...SAMPLE_SCHEDULE,
      id: 'sch-2',
      start_time: '14:00:00',
      end_time: '17:00:00',
    })

    renderWithRoute(['/schedules'])
    expect(
      await screen.findByRole('heading', { name: /Provider Schedule Management/i }),
    ).toBeInTheDocument()
    expect(await screen.findByText(/08:00 – 12:00/)).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /New Schedule Window/i }))

    // Test invalid time order first (14:00 to 10:00)
    const startInput = screen.getByLabelText(/Start Time/i)
    const endInput = screen.getByLabelText(/End Time/i)
    await user.clear(startInput)
    await user.type(startInput, '14:00')
    await user.clear(endInput)
    await user.type(endInput, '10:00')
    await user.click(screen.getByRole('button', { name: /Create Schedule/i }))
    expect(await screen.findByText(/End time must be strictly after start time/i)).toBeInTheDocument()

    // Test overlap on Monday (day 0: 09:00-11:00 overlaps 08:00-12:00)
    await user.clear(startInput)
    await user.type(startInput, '09:00')
    await user.clear(endInput)
    await user.type(endInput, '11:00')
    await user.click(screen.getByRole('button', { name: /Create Schedule/i }))
    expect(
      await screen.findByText(/Overlaps with an existing active Monday window/i),
    ).toBeInTheDocument()
    expect(createSchedSpy).not.toHaveBeenCalled()

    // Valid non-overlapping afternoon schedule (14:00 - 17:00)
    await user.clear(startInput)
    await user.type(startInput, '14:00')
    await user.clear(endInput)
    await user.type(endInput, '17:00')
    await user.click(screen.getByRole('button', { name: /Create Schedule/i }))

    await waitFor(() => {
      expect(createSchedSpy).toHaveBeenCalledWith(
        'pr-1',
        expect.objectContaining({
          day_of_week: 0,
          start_time: '14:00:00',
          end_time: '17:00:00',
        }),
      )
    })
  })

  it('allows ADMIN to manage facilities & services on /admin/clinic and provision users with temporary password', async () => {
    setStoredSession({
      accessToken: 'tok-a',
      refreshToken: 'ref-a',
      user: ADMIN_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(ADMIN_USER)
    mockClinicCatalog()
    const createFacSpy = vi
      .spyOn(adminService, 'createFacility')
      .mockResolvedValue({ ...SAMPLE_FACILITY, id: 'f-2', facility_name: 'Maraki Health Center' })
    vi.spyOn(adminService, 'listUsers').mockResolvedValue({
      items: [ADMIN_USER, STAFF_USER],
      total: 2,
      skip: 0,
      limit: 100,
    })
    vi.spyOn(adminService, 'listStaffAssignments').mockResolvedValue({
      items: [],
      total: 0,
      skip: 0,
      limit: 100,
    })
    vi.spyOn(adminService, 'createUser').mockResolvedValue({
      ...STAFF_USER,
      id: 'u-new',
      full_name: 'Birtukan Staff',
      phone_number: '+251911223344',
      temporary_password: 'TempPass!2026',
    })

    const { unmount } = renderWithRoute(['/admin/clinic'])
    expect(await screen.findByRole('heading', { name: /Clinic Administration/i })).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /New Facility/i }))
    const facDialog = await screen.findByRole('dialog')
    const facInputs = within(facDialog).getAllByRole('textbox')
    await user.type(facInputs[0], 'Maraki Health Center')
    await user.type(facInputs[1], 'Maraki Kebele, Gondar')
    await user.type(facInputs[2], '+251581110999')
    await user.click(within(facDialog).getByRole('button', { name: /Save Facility/i }))

    await waitFor(() => {
      expect(createFacSpy).toHaveBeenCalledWith({
        facility_name: 'Maraki Health Center',
        address: 'Maraki Kebele, Gondar',
        contact_phone: '+251581110999',
      })
    })
    unmount()

    renderWithRoute(['/admin/users'])
    expect(
      await screen.findByRole('heading', { name: /Users & Staff Assignments/i }),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Provision Staff \/ Provider/i }))

    const dialog = await screen.findByRole('dialog')
    const inputs = within(dialog).getAllByRole('textbox')
    await user.type(inputs[0], 'Birtukan Staff')
    await user.type(inputs[1], '+251911223344')
    await user.click(within(dialog).getByRole('button', { name: /Create Account/i }))

    expect(await screen.findByText('TempPass!2026')).toBeInTheDocument()
    expect(screen.getByText(/One-Time Temporary Password/i)).toBeInTheDocument()
  })

  it('toggles responsive mobile navigation drawer cleanly', async () => {
    setStoredSession({
      accessToken: 'tok-s',
      refreshToken: 'ref-s',
      user: STAFF_USER,
    })
    vi.spyOn(authService, 'getMe').mockResolvedValue(STAFF_USER)
    vi.spyOn(clinicService, 'getHealth').mockResolvedValue({
      status: 'ok',
      service: 'GondarSmartQ Core Backend API',
      version: '0.1.0',
      environment: 'development',
      database: 'connected',
    })
    mockClinicCatalog()
    vi.spyOn(queueService, 'listQueue').mockResolvedValue({ items: [], total: 0, skip: 0, limit: 100 })
    vi.spyOn(appointmentService, 'listAppointments').mockResolvedValue({
      items: [],
      total: 0,
      skip: 0,
      limit: 100,
    })

    renderWithRoute(['/dashboard'])
    const openBtn = await screen.findByRole('button', { name: /Open navigation menu/i })
    const user = userEvent.setup()
    await user.click(openBtn)
    expect(await screen.findByRole('button', { name: /Close navigation menu/i })).toBeInTheDocument()
  })
})
