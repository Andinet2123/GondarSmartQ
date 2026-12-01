package com.gondarsmartq.patient.data.repositories

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.local.ClinicLocalDataSource
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.data.models.toDomain
import com.gondarsmartq.patient.data.remote.RemoteClinicDataSource
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import com.gondarsmartq.patient.domain.repositories.ClinicRepository
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class ClinicRepositoryImpl @Inject constructor(
    private val remoteDataSource: RemoteClinicDataSource,
    private val localDataSource: ClinicLocalDataSource,
) : ClinicRepository {

    override suspend fun getFacilities(
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<Facility>> {
        return when (val remote = remoteDataSource.listFacilities(skip, limit, search)) {
            is AppResult.Success -> {
                val mapped = remote.data.items.map { it.toDomain() }
                localDataSource.saveFacilities(mapped)
                AppResult.Success(
                    PagedDirectoryResult(
                        items = mapped,
                        total = remote.data.total,
                        skip = remote.data.skip,
                        limit = remote.data.limit,
                        isFromCache = false,
                    ),
                )
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedFacilities(skip, limit, search)
                        ?.let { cached -> AppResult.Success(cached) }
                        ?: remote
                } else {
                    remote
                }
            }
        }
    }

    override suspend fun getFacilityDetails(facilityId: String): AppResult<ItemDetailResult<Facility>> {
        return when (val remote = remoteDataSource.getFacility(facilityId)) {
            is AppResult.Success -> {
                val domain = remote.data.toDomain()
                localDataSource.saveFacilities(listOf(domain))
                AppResult.Success(ItemDetailResult(item = domain, isFromCache = false))
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedFacility(facilityId)
                        ?.let { cached -> AppResult.Success(cached) }
                        ?: remote
                } else {
                    remote
                }
            }
        }
    }

    override suspend fun getDepartments(
        facilityId: String?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<Department>> {
        return when (val remote = remoteDataSource.listDepartments(facilityId, skip, limit, search)) {
            is AppResult.Success -> {
                val mapped = remote.data.items.map { it.toDomain() }
                localDataSource.saveDepartments(mapped)
                AppResult.Success(
                    PagedDirectoryResult(
                        items = mapped,
                        total = remote.data.total,
                        skip = remote.data.skip,
                        limit = remote.data.limit,
                        isFromCache = false,
                    ),
                )
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedDepartments(facilityId, skip, limit, search)
                        ?.let { cached -> AppResult.Success(cached) }
                        ?: remote
                } else {
                    remote
                }
            }
        }
    }

    override suspend fun getDepartmentDetails(departmentId: String): AppResult<ItemDetailResult<Department>> {
        return when (val remote = remoteDataSource.getDepartment(departmentId)) {
            is AppResult.Success -> {
                val domain = remote.data.toDomain()
                localDataSource.saveDepartments(listOf(domain))
                AppResult.Success(ItemDetailResult(item = domain, isFromCache = false))
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedDepartment(departmentId)
                        ?.let { cached -> AppResult.Success(cached) }
                        ?: remote
                } else {
                    remote
                }
            }
        }
    }

    override suspend fun getServices(
        facilityId: String?,
        departmentId: String?,
        serviceType: ServiceType?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<MedicalService>> {
        return when (
            val remote = remoteDataSource.listServices(
                facilityId = facilityId,
                departmentId = departmentId,
                serviceType = serviceType,
                skip = skip,
                limit = limit,
                search = search,
            )
        ) {
            is AppResult.Success -> {
                val mapped = remote.data.items.map { it.toDomain() }
                localDataSource.saveServices(mapped)
                AppResult.Success(
                    PagedDirectoryResult(
                        items = mapped,
                        total = remote.data.total,
                        skip = remote.data.skip,
                        limit = remote.data.limit,
                        isFromCache = false,
                    ),
                )
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedServices(
                        facilityId = facilityId,
                        departmentId = departmentId,
                        serviceType = serviceType,
                        skip = skip,
                        limit = limit,
                        search = search,
                    )?.let { cached -> AppResult.Success(cached) } ?: remote
                } else {
                    remote
                }
            }
        }
    }

    override suspend fun getServiceDetails(serviceId: String): AppResult<ItemDetailResult<MedicalService>> {
        return when (val remote = remoteDataSource.getService(serviceId)) {
            is AppResult.Success -> {
                val domain = remote.data.toDomain()
                localDataSource.saveServices(listOf(domain))
                AppResult.Success(ItemDetailResult(item = domain, isFromCache = false))
            }
            is AppResult.Error -> {
                if (isRecoverableConnectivityError(remote.error)) {
                    localDataSource.getCachedService(serviceId)
                        ?.let { cached -> AppResult.Success(cached) }
                        ?: remote
                } else {
                    remote
                }
            }
        }
    }

    private fun isRecoverableConnectivityError(error: AppError): Boolean = when (error) {
        is AppError.NetworkError -> true
        is AppError.HttpError -> error.statusCode in 500..599
        is AppError.SerializationError,
        is AppError.UnexpectedError -> false
    }
}
