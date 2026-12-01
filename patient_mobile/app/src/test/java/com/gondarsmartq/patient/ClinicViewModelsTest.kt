package com.gondarsmartq.patient

import androidx.lifecycle.SavedStateHandle
import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import com.gondarsmartq.patient.domain.repositories.ClinicRepository
import com.gondarsmartq.patient.domain.usecases.GetDepartmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetDepartmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilitiesUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServiceDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServicesUseCase
import com.gondarsmartq.patient.features.clinics.ClinicDirectoryViewModel
import com.gondarsmartq.patient.features.clinics.FacilityDetailViewModel
import com.gondarsmartq.patient.features.clinics.ServiceDetailViewModel
import com.gondarsmartq.patient.features.clinics.ServiceListViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

private class FakeClinicRepository : ClinicRepository {
    var nextFacilitiesResult: AppResult<PagedDirectoryResult<Facility>> = AppResult.Success(
        PagedDirectoryResult(items = emptyList(), total = 0, skip = 0, limit = 20),
    )
    var nextFacilityDetailResult: AppResult<ItemDetailResult<Facility>>? = null
    var nextDepartmentsResult: AppResult<PagedDirectoryResult<Department>> = AppResult.Success(
        PagedDirectoryResult(items = emptyList(), total = 0, skip = 0, limit = 50),
    )
    var nextDepartmentDetailResult: AppResult<ItemDetailResult<Department>>? = null
    var nextServicesResult: AppResult<PagedDirectoryResult<MedicalService>> = AppResult.Success(
        PagedDirectoryResult(items = emptyList(), total = 0, skip = 0, limit = 50),
    )
    var nextServiceDetailResult: AppResult<ItemDetailResult<MedicalService>>? = null

    val recordedFacilityQueries = mutableListOf<Pair<Int, String?>>()
    val recordedServiceFilters = mutableListOf<ServiceType?>()

    override suspend fun getFacilities(skip: Int, limit: Int, search: String?): AppResult<PagedDirectoryResult<Facility>> {
        recordedFacilityQueries.add(skip to search)
        return nextFacilitiesResult
    }

    override suspend fun getFacilityDetails(facilityId: String): AppResult<ItemDetailResult<Facility>> =
        nextFacilityDetailResult ?: AppResult.Error(AppError.HttpError(404, "Not found"))

    override suspend fun getDepartments(
        facilityId: String?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<Department>> = nextDepartmentsResult

    override suspend fun getDepartmentDetails(departmentId: String): AppResult<ItemDetailResult<Department>> =
        nextDepartmentDetailResult ?: AppResult.Error(AppError.HttpError(404, "Not found"))

    override suspend fun getServices(
        facilityId: String?,
        departmentId: String?,
        serviceType: ServiceType?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<MedicalService>> {
        recordedServiceFilters.add(serviceType)
        return nextServicesResult
    }

    override suspend fun getServiceDetails(serviceId: String): AppResult<ItemDetailResult<MedicalService>> =
        nextServiceDetailResult ?: AppResult.Error(AppError.HttpError(404, "Not found"))
}

@OptIn(ExperimentalCoroutinesApi::class)
class ClinicViewModelsTest {

    private val dispatcher = StandardTestDispatcher()

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule(dispatcher)

    private val fac1 = Facility("f1", "Gondar Poly Clinic", "Kebele 18", "+251581110001", true, "t1", "t2")
    private val fac2 = Facility("f2", "Azezo Health Center", "Azezo", "+251581110002", true, "t1", "t2")
    private val dept1 = Department("d1", "f1", "General OPD", "Walk-in and scheduled outpatient care", true, "t1", "t2")
    private val svc1 = MedicalService("s1", "d1", "General Consultation", ServiceType.GENERAL, 15.0, true, "t1", "t2")

    @Test
    fun `ClinicDirectoryViewModel loads initial list, handles errors and retry, debounces search, and paginates`() = runTest(dispatcher) {
        val repo = FakeClinicRepository()
        repo.nextFacilitiesResult = AppResult.Error(AppError.NetworkError("Network down"))

        val vm = ClinicDirectoryViewModel(GetFacilitiesUseCase(repo))
        assertTrue(vm.uiState.value.isLoading)

        advanceUntilIdle()
        assertFalse(vm.uiState.value.isLoading)
        assertEquals("Network down", vm.uiState.value.errorMessage)

        // Retry succeeds with page 1 of 2
        repo.nextFacilitiesResult = AppResult.Success(
            PagedDirectoryResult(listOf(fac1), total = 2, skip = 0, limit = 20, isFromCache = true, cachedAtEpochMs = 1733040000000L),
        )
        vm.retry()
        advanceUntilIdle()
        assertNull(vm.uiState.value.errorMessage)
        assertTrue(vm.uiState.value.isFromCache)
        assertEquals(1, vm.uiState.value.facilities.size)

        // Pagination appends page 2 cleanly
        repo.nextFacilitiesResult = AppResult.Success(
            PagedDirectoryResult(listOf(fac2), total = 2, skip = 1, limit = 20),
        )
        vm.loadMore()
        advanceUntilIdle()
        assertEquals(2, vm.uiState.value.facilities.size)

        // Debounced search skips intermediate keystroke "Az" and fires "Azezo" after 300ms
        val beforeSearchCount = repo.recordedFacilityQueries.size
        vm.onSearchQueryChange("Az")
        advanceTimeBy(100)
        vm.onSearchQueryChange("Azezo")
        advanceTimeBy(350)
        advanceUntilIdle()
        assertEquals(beforeSearchCount + 1, repo.recordedFacilityQueries.size)
        assertEquals("Azezo", repo.recordedFacilityQueries.last().second)
    }

    @Test
    fun `FacilityDetailViewModel loads facility, departments, and services cleanly`() = runTest(dispatcher) {
        val repo = FakeClinicRepository().apply {
            nextFacilityDetailResult = AppResult.Success(ItemDetailResult(fac1))
            nextDepartmentsResult = AppResult.Success(PagedDirectoryResult(listOf(dept1), 1, 0, 50))
            nextServicesResult = AppResult.Success(PagedDirectoryResult(listOf(svc1), 1, 0, 20))
        }
        val vm = FacilityDetailViewModel(
            savedStateHandle = SavedStateHandle(mapOf(ScreenRoute.ARG_FACILITY_ID to "f1")),
            getFacilityDetails = GetFacilityDetailsUseCase(repo),
            getDepartments = GetDepartmentsUseCase(repo),
            getServices = GetServicesUseCase(repo),
        )
        advanceUntilIdle()
        assertFalse(vm.uiState.value.isLoading)
        assertEquals("Gondar Poly Clinic", vm.uiState.value.facility?.facilityName)
        assertEquals(1, vm.uiState.value.departments.size)
        assertEquals(1, vm.uiState.value.servicesPreview.size)
    }

    @Test
    fun `ServiceListViewModel filters by ServiceType and ServiceDetailViewModel resolves parent links`() = runTest(dispatcher) {
        val repo = FakeClinicRepository().apply {
            nextFacilityDetailResult = AppResult.Success(ItemDetailResult(fac1))
            nextDepartmentDetailResult = AppResult.Success(ItemDetailResult(dept1))
            nextServicesResult = AppResult.Success(PagedDirectoryResult(listOf(svc1), 1, 0, 25))
            nextServiceDetailResult = AppResult.Success(ItemDetailResult(svc1))
        }

        val listVm = ServiceListViewModel(
            savedStateHandle = SavedStateHandle(mapOf(ScreenRoute.ARG_FACILITY_ID to "f1")),
            getServices = GetServicesUseCase(repo),
            getFacilityDetails = GetFacilityDetailsUseCase(repo),
            getDepartmentDetails = GetDepartmentDetailsUseCase(repo),
        )
        advanceUntilIdle()
        assertEquals(1, listVm.uiState.value.services.size)

        listVm.onServiceTypeSelected(ServiceType.PEDIATRIC)
        advanceUntilIdle()
        assertEquals(ServiceType.PEDIATRIC, repo.recordedServiceFilters.last())

        val detailVm = ServiceDetailViewModel(
            savedStateHandle = SavedStateHandle(mapOf(ScreenRoute.ARG_SERVICE_ID to "s1")),
            getServiceDetails = GetServiceDetailsUseCase(repo),
            getDepartmentDetails = GetDepartmentDetailsUseCase(repo),
            getFacilityDetails = GetFacilityDetailsUseCase(repo),
        )
        advanceUntilIdle()
        assertNotNull(detailVm.uiState.value.service)
        assertEquals("General OPD", detailVm.uiState.value.department?.departmentName)
        assertEquals("Gondar Poly Clinic", detailVm.uiState.value.facility?.facilityName)
    }
}
