package com.gondarsmartq.patient.data.remote

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.ClinicApiService
import com.gondarsmartq.patient.core.network.safeApiCall
import com.gondarsmartq.patient.data.models.DepartmentResponse
import com.gondarsmartq.patient.data.models.FacilityResponse
import com.gondarsmartq.patient.data.models.PaginatedResponse
import com.gondarsmartq.patient.data.models.ServiceResponse
import com.gondarsmartq.patient.data.models.ServiceType
import javax.inject.Inject

class RemoteClinicDataSource @Inject constructor(
    private val clinicApiService: ClinicApiService,
) {
    suspend fun listFacilities(
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PaginatedResponse<FacilityResponse>> = safeApiCall {
        clinicApiService.listFacilities(
            skip = skip,
            limit = limit,
            search = search?.trim()?.takeIf { it.isNotEmpty() },
            isActive = true,
        )
    }

    suspend fun getFacility(facilityId: String): AppResult<FacilityResponse> = safeApiCall {
        clinicApiService.getFacility(facilityId)
    }

    suspend fun listDepartments(
        facilityId: String?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PaginatedResponse<DepartmentResponse>> = safeApiCall {
        clinicApiService.listDepartments(
            facilityId = facilityId,
            skip = skip,
            limit = limit,
            search = search?.trim()?.takeIf { it.isNotEmpty() },
            isActive = true,
        )
    }

    suspend fun getDepartment(departmentId: String): AppResult<DepartmentResponse> = safeApiCall {
        clinicApiService.getDepartment(departmentId)
    }

    suspend fun listServices(
        facilityId: String?,
        departmentId: String?,
        serviceType: ServiceType?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PaginatedResponse<ServiceResponse>> = safeApiCall {
        clinicApiService.listServices(
            departmentId = departmentId,
            facilityId = facilityId,
            serviceType = serviceType?.name,
            skip = skip,
            limit = limit,
            search = search?.trim()?.takeIf { it.isNotEmpty() },
            isActive = true,
        )
    }

    suspend fun getService(serviceId: String): AppResult<ServiceResponse> = safeApiCall {
        clinicApiService.getService(serviceId)
    }
}
