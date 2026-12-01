import type {
  AppointmentCancelRequest,
  AppointmentRescheduleRequest,
  AppointmentResponse,
  AppointmentStatus,
  PaginatedResponse,
  UserRole,
} from '../types/api'
import { apiClient } from './apiClient'

export const appointmentService = {
  async listAppointments(
    role: UserRole,
    params?: {
      skip?: number
      limit?: number
      facility_id?: string
      department_id?: string
      service_id?: string
      provider_id?: string
      date?: string
      status?: AppointmentStatus
      reference_number?: string
    },
  ): Promise<PaginatedResponse<AppointmentResponse>> {
    if (role === 'PROVIDER') {
      const { data } = await apiClient.get<PaginatedResponse<AppointmentResponse>>(
        '/providers/me/appointments',
        {
          params: {
            skip: params?.skip,
            limit: params?.limit,
            date: params?.date,
            status: params?.status,
          },
        },
      )
      return data
    }

    if (role === 'ADMIN') {
      const { data } = await apiClient.get<PaginatedResponse<AppointmentResponse>>(
        '/admin/appointments',
        {
          params: {
            skip: params?.skip,
            limit: params?.limit,
            facility_id: params?.facility_id,
            department_id: params?.department_id,
            provider_id: params?.provider_id,
            date: params?.date,
            status: params?.status,
            reference_number: params?.reference_number,
          },
        },
      )
      return data
    }

    const { data } = await apiClient.get<PaginatedResponse<AppointmentResponse>>(
      '/staff/appointments',
      {
        params: {
          skip: params?.skip,
          limit: params?.limit,
          reference_number: params?.reference_number,
          date: params?.date,
          department_id: params?.department_id,
          service_id: params?.service_id,
          provider_id: params?.provider_id,
          status: params?.status,
        },
      },
    )
    return data
  },

  async confirm(appointmentId: string): Promise<AppointmentResponse> {
    const { data } = await apiClient.patch<AppointmentResponse>(
      `/staff/appointments/${appointmentId}/confirm`,
    )
    return data
  },

  async checkIn(appointmentId: string): Promise<AppointmentResponse> {
    const { data } = await apiClient.patch<AppointmentResponse>(
      `/staff/appointments/${appointmentId}/check-in`,
    )
    return data
  },

  async complete(role: UserRole, appointmentId: string): Promise<AppointmentResponse> {
    const endpoint =
      role === 'PROVIDER'
        ? `/providers/me/appointments/${appointmentId}/complete`
        : `/staff/appointments/${appointmentId}/complete`
    const { data } = await apiClient.patch<AppointmentResponse>(endpoint)
    return data
  },

  async markNoShow(appointmentId: string): Promise<AppointmentResponse> {
    const { data } = await apiClient.patch<AppointmentResponse>(
      `/staff/appointments/${appointmentId}/no-show`,
    )
    return data
  },

  async cancel(
    role: UserRole,
    appointmentId: string,
    payload: AppointmentCancelRequest,
  ): Promise<AppointmentResponse> {
    const endpoint =
      role === 'ADMIN'
        ? `/admin/appointments/${appointmentId}/cancel`
        : `/staff/appointments/${appointmentId}/cancel`
    const { data } = await apiClient.post<AppointmentResponse>(endpoint, payload)
    return data
  },

  async reschedule(
    role: UserRole,
    appointmentId: string,
    payload: AppointmentRescheduleRequest,
  ): Promise<AppointmentResponse> {
    const endpoint =
      role === 'ADMIN'
        ? `/admin/appointments/${appointmentId}/reschedule`
        : `/staff/appointments/${appointmentId}/reschedule`
    const { data } = await apiClient.post<AppointmentResponse>(endpoint, payload)
    return data
  },
}
