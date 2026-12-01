package com.gondarsmartq.patient.domain.usecases

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import com.gondarsmartq.patient.domain.repositories.ClinicRepository
import javax.inject.Inject

class GetFacilitiesUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(
        skip: Int = 0,
        limit: Int = 20,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<Facility>> =
        clinicRepository.getFacilities(skip = skip, limit = limit, search = search)
}

class GetFacilityDetailsUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(facilityId: String): AppResult<ItemDetailResult<Facility>> =
        clinicRepository.getFacilityDetails(facilityId)
}

class GetDepartmentsUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(
        facilityId: String? = null,
        skip: Int = 0,
        limit: Int = 50,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<Department>> =
        clinicRepository.getDepartments(facilityId = facilityId, skip = skip, limit = limit, search = search)
}

class GetDepartmentDetailsUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(departmentId: String): AppResult<ItemDetailResult<Department>> =
        clinicRepository.getDepartmentDetails(departmentId)
}

class GetServicesUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(
        facilityId: String? = null,
        departmentId: String? = null,
        serviceType: ServiceType? = null,
        skip: Int = 0,
        limit: Int = 50,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<MedicalService>> = clinicRepository.getServices(
        facilityId = facilityId,
        departmentId = departmentId,
        serviceType = serviceType,
        skip = skip,
        limit = limit,
        search = search,
    )
}

class GetServiceDetailsUseCase @Inject constructor(
    private val clinicRepository: ClinicRepository,
) {
    suspend operator fun invoke(serviceId: String): AppResult<ItemDetailResult<MedicalService>> =
        clinicRepository.getServiceDetails(serviceId)
}
