export type UserRole = 'PATIENT' | 'STAFF' | 'PROVIDER' | 'ADMIN'

export type StaffDashboardRole = Exclude<UserRole, 'PATIENT'>

export type ServiceType = 'GENERAL' | 'PEDIATRIC' | 'MATERNITY' | 'EMERGENCY'

export type AppointmentStatus =
  | 'BOOKED'
  | 'CONFIRMED'
  | 'CHECKED_IN'
  | 'CANCELLED'
  | 'COMPLETED'
  | 'NO_SHOW'

export type QueuePriority = 'NORMAL' | 'PRIORITY' | 'EMERGENCY'

export type QueueStatus =
  | 'WAITING'
  | 'CALLED'
  | 'IN_SERVICE'
  | 'COMPLETED'
  | 'SKIPPED'
  | 'CANCELLED'

export type NotificationType =
  | 'APPOINTMENT_BOOKED'
  | 'APPOINTMENT_CONFIRMED'
  | 'APPOINTMENT_CANCELLED'
  | 'APPOINTMENT_RESCHEDULED'
  | 'QUEUE_CHECKED_IN'
  | 'QUEUE_APPROACHING'
  | 'QUEUE_CALLED'

export type NotificationStatus =
  | 'PENDING'
  | 'PROCESSING'
  | 'SUBMITTED'
  | 'DELIVERED'
  | 'FAILED'
  | 'CANCELLED'

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  skip: number
  limit: number
}

export interface HealthResponse {
  status: string
  service: string
  version: string
  environment: string
  database: string
}

export interface UserResponse {
  id: string
  full_name: string
  phone_number: string
  email: string | null
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface LoginRequest {
  identifier: string
  password: string
}

export interface RefreshRequest {
  refresh_token: string
}

export interface LogoutRequest {
  refresh_token: string
}

export interface ChangePasswordRequest {
  current_password: string
  new_password: string
  new_password_confirm: string
}

export interface MessageResponse {
  detail: string
}

export interface TokenPairResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserResponse
}

export interface FacilityResponse {
  id: string
  facility_name: string
  address: string
  contact_phone: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface FacilityCreateRequest {
  facility_name: string
  address: string
  contact_phone: string
}

export type FacilityUpdateRequest = FacilityCreateRequest

export interface DepartmentCreateRequest {
  facility_id: string
  department_name: string
  description?: string | null
}

export interface DepartmentUpdateRequest {
  department_name: string
  description?: string | null
}

export interface ServiceCreateRequest {
  department_id: string
  service_name: string
  service_type: ServiceType
  average_consultation_minutes: number
}

export interface ServiceUpdateRequest {
  service_name: string
  service_type: ServiceType
  average_consultation_minutes: number
}

export interface StatusUpdateRequest {
  is_active: boolean
}

export interface ProviderCreateRequest {
  user_id: string
  department_id: string
}

export interface ProviderDepartmentUpdateRequest {
  department_id: string
}

export interface ProviderScheduleCreateRequest {
  day_of_week: number
  start_time: string
  end_time: string
  slot_duration_minutes: number
  effective_from?: string | null
  effective_until?: string | null
}

export type ProviderScheduleUpdateRequest = ProviderScheduleCreateRequest

export interface ProviderScheduleResponse {
  id: string
  provider_id: string
  day_of_week: number
  start_time: string
  end_time: string
  slot_duration_minutes: number
  is_active: boolean
  effective_from: string | null
  effective_until: string | null
  created_at: string
  updated_at: string
}

export interface AdminUserCreateRequest {
  full_name: string
  phone_number: string
  email?: string | null
  role: 'STAFF' | 'PROVIDER'
  password?: string | null
}

export interface AdminUserProvisionResponse extends UserResponse {
  temporary_password: string | null
}

export interface AdminPasswordResetRequest {
  new_password: string
  new_password_confirm: string
}

export interface StaffAssignmentCreateRequest {
  user_id: string
  facility_id: string
}

export interface StaffAssignmentFacilityUpdateRequest {
  facility_id: string
}

export interface StaffAssignmentResponse {
  id: string
  user_id: string
  facility_id: string
  staff_name: string
  facility_name: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface DepartmentResponse {
  id: string
  facility_id: string
  department_name: string
  description: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ServiceResponse {
  id: string
  department_id: string
  service_name: string
  service_type: ServiceType
  average_consultation_minutes: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ProviderResponse {
  id: string
  user_id: string
  department_id: string
  facility_id: string
  full_name: string
  department_name: string
  facility_name: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface AppointmentAuditLogResponse {
  id: string
  changed_by_user_id: string | null
  action: string
  from_status: string | null
  to_status: string
  previous_provider_id: string | null
  previous_scheduled_at: string | null
  notes: string | null
  created_at: string
}

export interface AppointmentResponse {
  id: string
  reference_number: string
  patient_id: string
  patient_name: string
  facility_id: string
  facility_name: string
  department_id: string
  department_name: string
  service_id: string
  service_name: string
  provider_id: string
  provider_name: string
  scheduled_at: string
  scheduled_end_at: string
  scheduled_at_clinic: string
  patient_notes: string | null
  status: AppointmentStatus
  cancellation_reason: string | null
  cancelled_at: string | null
  checked_in_at: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
  audit_logs: AppointmentAuditLogResponse[]
}

export interface AppointmentCancelRequest {
  cancellation_reason: string
}

export interface AppointmentRescheduleRequest {
  provider_id?: string | null
  scheduled_at: string
  reason?: string | null
}

export interface StaffQueueTicketResponse {
  id: string
  ticket_number: string
  facility_id: string
  facility_name: string
  department_id: string
  department_name: string
  service_id: string
  service_name: string
  service_type: ServiceType
  provider_id: string | null
  provider_name: string | null
  appointment_id: string | null
  queue_date: string
  queue_number: number
  priority: QueuePriority
  status: QueueStatus
  is_walk_in: boolean
  emergency_escalated: boolean
  emergency_guidance: string | null
  queue_position: number | null
  queue_ahead: number
  called: boolean
  checked_in_at: string
  called_at: string | null
  service_started_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  patient_id: string
  patient_name: string
  registered_by_user_id: string | null
  notes: string | null
}

export interface QueueEventResponse {
  id: string
  actor_user_id: string | null
  event_type: string
  from_status: string | null
  to_status: string
  reason: string | null
  event_metadata: Record<string, unknown> | null
  created_at: string
}

export interface WalkInCreateRequest {
  patient_phone: string
  facility_id: string
  department_id: string
  service_id: string
  provider_id?: string | null
  priority: 'NORMAL' | 'PRIORITY'
  notes?: string | null
}

export interface CallNextRequest {
  facility_id?: string | null
  department_id?: string | null
  service_id?: string | null
  provider_id?: string | null
}

export interface QueueActionReasonRequest {
  reason?: string | null
}

export interface WaitingTimeEstimateResponse {
  ticket_id: string
  ticket_number: string
  queue_status: QueueStatus
  queue_position: number | null
  queue_ahead: number
  estimated_wait_minutes: number | null
  unit: string
  prediction_status:
    | 'success'
    | 'ai_unavailable'
    | 'invalid_ai_response'
    | 'not_applicable'
    | 'excluded_emergency'
  is_ai_prediction: boolean
  model_version: string | null
  data_source: string | null
  generated_at: string
  disclaimer: string
  emergency_guidance: string | null
}

export interface NotificationResponse {
  id: string
  notification_type: NotificationType
  channel: 'SMS'
  recipient_phone: string
  patient_id: string
  facility_id: string | null
  appointment_id: string | null
  queue_ticket_id: string | null
  template_id: string
  message_body: string
  status: NotificationStatus
  provider_name: string | null
  provider_message_ref: string | null
  attempt_count: number
  max_attempts: number
  next_retry_at: string | null
  last_attempt_at: string | null
  submitted_at: string | null
  delivered_at: string | null
  failure_code: string | null
  failure_reason: string | null
  idempotency_key: string
  created_at: string
  updated_at: string
}
