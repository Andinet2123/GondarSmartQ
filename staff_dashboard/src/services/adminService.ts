import type {
  AdminPasswordResetRequest,
  AdminUserCreateRequest,
  AdminUserProvisionResponse,
  DepartmentCreateRequest,
  DepartmentResponse,
  DepartmentUpdateRequest,
  FacilityCreateRequest,
  FacilityResponse,
  FacilityUpdateRequest,
  MessageResponse,
  PaginatedResponse,
  ProviderCreateRequest,
  ProviderDepartmentUpdateRequest,
  ProviderResponse,
  ProviderScheduleCreateRequest,
  ProviderScheduleResponse,
  ProviderScheduleUpdateRequest,
  ServiceCreateRequest,
  ServiceResponse,
  ServiceUpdateRequest,
  StaffAssignmentCreateRequest,
  StaffAssignmentFacilityUpdateRequest,
  StaffAssignmentResponse,
  StatusUpdateRequest,
  UserResponse,
  UserRole,
} from '../types/api'
import { apiClient } from './apiClient'

export const adminService = {
  // Facilities (ADMIN only mutations)
  async createFacility(payload: FacilityCreateRequest): Promise<FacilityResponse> {
    const { data } = await apiClient.post<FacilityResponse>('/facilities', payload)
    return data
  },
  async updateFacility(
    facilityId: string,
    payload: FacilityUpdateRequest,
  ): Promise<FacilityResponse> {
    const { data } = await apiClient.put<FacilityResponse>(
      `/facilities/${facilityId}`,
      payload,
    )
    return data
  },
  async setFacilityStatus(
    facilityId: string,
    payload: StatusUpdateRequest,
  ): Promise<FacilityResponse> {
    const { data } = await apiClient.patch<FacilityResponse>(
      `/facilities/${facilityId}/status`,
      payload,
    )
    return data
  },

  // Departments (ADMIN only mutations)
  async createDepartment(payload: DepartmentCreateRequest): Promise<DepartmentResponse> {
    const { data } = await apiClient.post<DepartmentResponse>('/departments', payload)
    return data
  },
  async updateDepartment(
    departmentId: string,
    payload: DepartmentUpdateRequest,
  ): Promise<DepartmentResponse> {
    const { data } = await apiClient.put<DepartmentResponse>(
      `/departments/${departmentId}`,
      payload,
    )
    return data
  },
  async setDepartmentStatus(
    departmentId: string,
    payload: StatusUpdateRequest,
  ): Promise<DepartmentResponse> {
    const { data } = await apiClient.patch<DepartmentResponse>(
      `/departments/${departmentId}/status`,
      payload,
    )
    return data
  },

  // Services (ADMIN only mutations)
  async createService(payload: ServiceCreateRequest): Promise<ServiceResponse> {
    const { data } = await apiClient.post<ServiceResponse>('/services', payload)
    return data
  },
  async updateService(
    serviceId: string,
    payload: ServiceUpdateRequest,
  ): Promise<ServiceResponse> {
    const { data } = await apiClient.put<ServiceResponse>(
      `/services/${serviceId}`,
      payload,
    )
    return data
  },
  async setServiceStatus(
    serviceId: string,
    payload: StatusUpdateRequest,
  ): Promise<ServiceResponse> {
    const { data } = await apiClient.patch<ServiceResponse>(
      `/services/${serviceId}/status`,
      payload,
    )
    return data
  },

  // Providers (ADMIN only mutations)
  async createProvider(payload: ProviderCreateRequest): Promise<ProviderResponse> {
    const { data } = await apiClient.post<ProviderResponse>('/admin/providers', payload)
    return data
  },
  async updateProviderDepartment(
    providerId: string,
    payload: ProviderDepartmentUpdateRequest,
  ): Promise<ProviderResponse> {
    const { data } = await apiClient.patch<ProviderResponse>(
      `/admin/providers/${providerId}/department`,
      payload,
    )
    return data
  },
  async setProviderStatus(
    providerId: string,
    payload: StatusUpdateRequest,
  ): Promise<ProviderResponse> {
    const { data } = await apiClient.patch<ProviderResponse>(
      `/admin/providers/${providerId}/status`,
      payload,
    )
    return data
  },

  // Provider Schedules (ADMIN or facility-assigned STAFF)
  async listProviderSchedules(
    providerId: string,
    params?: { is_active?: boolean },
  ): Promise<ProviderScheduleResponse[]> {
    const { data } = await apiClient.get<ProviderScheduleResponse[]>(
      `/admin/providers/${providerId}/schedules`,
      { params },
    )
    return data
  },
  async createProviderSchedule(
    providerId: string,
    payload: ProviderScheduleCreateRequest,
  ): Promise<ProviderScheduleResponse> {
    const { data } = await apiClient.post<ProviderScheduleResponse>(
      `/admin/providers/${providerId}/schedules`,
      payload,
    )
    return data
  },
  async updateProviderSchedule(
    providerId: string,
    scheduleId: string,
    payload: ProviderScheduleUpdateRequest,
  ): Promise<ProviderScheduleResponse> {
    const { data } = await apiClient.put<ProviderScheduleResponse>(
      `/admin/providers/${providerId}/schedules/${scheduleId}`,
      payload,
    )
    return data
  },
  async setProviderScheduleStatus(
    providerId: string,
    scheduleId: string,
    payload: StatusUpdateRequest,
  ): Promise<ProviderScheduleResponse> {
    const { data } = await apiClient.patch<ProviderScheduleResponse>(
      `/admin/providers/${providerId}/schedules/${scheduleId}/status`,
      payload,
    )
    return data
  },

  // Users (ADMIN only)
  async listUsers(params?: {
    skip?: number
    limit?: number
    role?: UserRole
    search?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<UserResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<UserResponse>>('/admin/users', {
      params,
    })
    return data
  },
  async createUser(payload: AdminUserCreateRequest): Promise<AdminUserProvisionResponse> {
    const { data } = await apiClient.post<AdminUserProvisionResponse>(
      '/admin/users',
      payload,
    )
    return data
  },
  async setUserStatus(
    userId: string,
    payload: StatusUpdateRequest,
  ): Promise<UserResponse> {
    const { data } = await apiClient.patch<UserResponse>(
      `/admin/users/${userId}/status`,
      payload,
    )
    return data
  },
  async resetUserPassword(
    userId: string,
    payload: AdminPasswordResetRequest,
  ): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>(
      `/admin/users/${userId}/reset-password`,
      payload,
    )
    return data
  },

  // Staff Facility Assignments (ADMIN only)
  async listStaffAssignments(params?: {
    skip?: number
    limit?: number
    user_id?: string
    facility_id?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<StaffAssignmentResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<StaffAssignmentResponse>>(
      '/admin/staff-assignments',
      { params },
    )
    return data
  },
  async createStaffAssignment(
    payload: StaffAssignmentCreateRequest,
  ): Promise<StaffAssignmentResponse> {
    const { data } = await apiClient.post<StaffAssignmentResponse>(
      '/admin/staff-assignments',
      payload,
    )
    return data
  },
  async updateStaffAssignmentFacility(
    assignmentId: string,
    payload: StaffAssignmentFacilityUpdateRequest,
  ): Promise<StaffAssignmentResponse> {
    const { data } = await apiClient.patch<StaffAssignmentResponse>(
      `/admin/staff-assignments/${assignmentId}/facility`,
      payload,
    )
    return data
  },
  async setStaffAssignmentStatus(
    assignmentId: string,
    payload: StatusUpdateRequest,
  ): Promise<StaffAssignmentResponse> {
    const { data } = await apiClient.patch<StaffAssignmentResponse>(
      `/admin/staff-assignments/${assignmentId}/status`,
      payload,
    )
    return data
  },
}
