import type {
  DepartmentResponse,
  FacilityResponse,
  HealthResponse,
  PaginatedResponse,
  ProviderResponse,
  ServiceResponse,
  ServiceType,
} from '../types/api'
import { apiClient } from './apiClient'

export const clinicService = {
  async getHealth(): Promise<HealthResponse> {
    const { data } = await apiClient.get<HealthResponse>('/health')
    return data
  },

  async listFacilities(params?: {
    skip?: number
    limit?: number
    search?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<FacilityResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<FacilityResponse>>(
      '/facilities',
      { params },
    )
    return data
  },

  async listDepartments(params?: {
    skip?: number
    limit?: number
    facility_id?: string
    search?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<DepartmentResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<DepartmentResponse>>(
      '/departments',
      { params },
    )
    return data
  },

  async listServices(params?: {
    skip?: number
    limit?: number
    department_id?: string
    facility_id?: string
    service_type?: ServiceType
    search?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<ServiceResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<ServiceResponse>>(
      '/services',
      { params },
    )
    return data
  },

  async listProviders(params?: {
    skip?: number
    limit?: number
    facility_id?: string
    department_id?: string
    search?: string
    is_active?: boolean
  }): Promise<PaginatedResponse<ProviderResponse>> {
    const { data } = await apiClient.get<PaginatedResponse<ProviderResponse>>(
      '/providers',
      { params },
    )
    return data
  },

  async getProvider(providerId: string): Promise<ProviderResponse> {
    const { data } = await apiClient.get<ProviderResponse>(`/providers/${providerId}`)
    return data
  },
}
