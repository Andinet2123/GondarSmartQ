import type {
  ChangePasswordRequest,
  LoginRequest,
  MessageResponse,
  TokenPairResponse,
  UserResponse,
} from '../types/api'
import { apiClient } from './apiClient'

export const authService = {
  async login(payload: LoginRequest): Promise<TokenPairResponse> {
    const { data } = await apiClient.post<TokenPairResponse>('/auth/login', payload)
    return data
  },

  async logout(refreshToken: string): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>('/auth/logout', {
      refresh_token: refreshToken,
    })
    return data
  },

  async getMe(): Promise<UserResponse> {
    const { data } = await apiClient.get<UserResponse>('/auth/me')
    return data
  },

  async changePassword(payload: ChangePasswordRequest): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>(
      '/auth/change-password',
      payload,
    )
    return data
  },
}
