import type {
  CallNextRequest,
  PaginatedResponse,
  QueueActionReasonRequest,
  QueueEventResponse,
  QueueStatus,
  StaffQueueTicketResponse,
  UserRole,
  WaitingTimeEstimateResponse,
  WalkInCreateRequest,
} from '../types/api'
import { apiClient } from './apiClient'

export type QueueAction =
  | 'call'
  | 'start'
  | 'complete'
  | 'skip'
  | 'requeue'
  | 'cancel'

export const queueService = {
  async listQueue(
    role: UserRole,
    params?: {
      skip?: number
      limit?: number
      facility_id?: string
      department_id?: string
      service_id?: string
      provider_id?: string
      date?: string
      status?: QueueStatus
      ticket_number?: string
    },
  ): Promise<PaginatedResponse<StaffQueueTicketResponse>> {
    if (role === 'PROVIDER') {
      const { data } = await apiClient.get<
        PaginatedResponse<StaffQueueTicketResponse>
      >('/providers/me/queue', {
        params: {
          skip: params?.skip,
          limit: params?.limit,
          date: params?.date,
          status: params?.status,
        },
      })
      return data
    }

    const { data } = await apiClient.get<PaginatedResponse<StaffQueueTicketResponse>>(
      '/staff/queue',
      { params },
    )
    return data
  },

  async callNext(
    role: UserRole,
    payload?: CallNextRequest,
  ): Promise<StaffQueueTicketResponse> {
    if (role === 'PROVIDER') {
      const { data } = await apiClient.post<StaffQueueTicketResponse>(
        '/providers/me/queue/call-next',
      )
      return data
    }
    const { data } = await apiClient.post<StaffQueueTicketResponse>(
      '/staff/queue/call-next',
      payload ?? {},
    )
    return data
  },

  async registerWalkIn(
    payload: WalkInCreateRequest,
  ): Promise<StaffQueueTicketResponse> {
    const { data } = await apiClient.post<StaffQueueTicketResponse>(
      '/staff/queue/walk-ins',
      payload,
    )
    return data
  },

  async transitionTicket(
    role: UserRole,
    ticketId: string,
    action: QueueAction,
    payload?: QueueActionReasonRequest,
  ): Promise<StaffQueueTicketResponse> {
    const basePath =
      role === 'PROVIDER'
        ? `/providers/me/queue/${ticketId}/${action}`
        : `/staff/queue/${ticketId}/${action}`
    const { data } = await apiClient.post<StaffQueueTicketResponse>(
      basePath,
      payload ?? {},
    )
    return data
  },

  async getEstimate(ticketId: string): Promise<WaitingTimeEstimateResponse> {
    const { data } = await apiClient.get<WaitingTimeEstimateResponse>(
      `/staff/queue/${ticketId}/estimate`,
    )
    return data
  },

  async getHistory(ticketId: string): Promise<QueueEventResponse[]> {
    const { data } = await apiClient.get<QueueEventResponse[]>(
      `/staff/queue/${ticketId}/history`,
    )
    return data
  },
}
