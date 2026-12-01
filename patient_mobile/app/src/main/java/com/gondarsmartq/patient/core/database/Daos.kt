package com.gondarsmartq.patient.core.database

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface FacilityCacheDao {
    @Query("SELECT * FROM cached_facilities WHERE isActive = 1 ORDER BY facilityName ASC")
    fun observeActiveFacilities(): Flow<List<CachedFacilityEntity>>

    @Query("SELECT * FROM cached_facilities WHERE isActive = 1 ORDER BY facilityName ASC")
    suspend fun getActiveFacilities(): List<CachedFacilityEntity>

    @Query("SELECT * FROM cached_facilities WHERE id = :facilityId LIMIT 1")
    suspend fun getFacilityById(facilityId: String): CachedFacilityEntity?

    @Query("SELECT * FROM cached_facilities WHERE id IN (:ids)")
    suspend fun getFacilitiesByIds(ids: List<String>): List<CachedFacilityEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CachedFacilityEntity>)

    @Query("DELETE FROM cached_facilities")
    suspend fun clearAll()
}

@Dao
interface DepartmentCacheDao {
    @Query(
        "SELECT * FROM cached_departments WHERE facilityId = :facilityId AND isActive = 1 ORDER BY departmentName ASC",
    )
    suspend fun getActiveDepartmentsByFacility(facilityId: String): List<CachedDepartmentEntity>

    @Query("SELECT * FROM cached_departments WHERE isActive = 1 ORDER BY departmentName ASC")
    suspend fun getAllActiveDepartments(): List<CachedDepartmentEntity>

    @Query("SELECT * FROM cached_departments WHERE id = :departmentId LIMIT 1")
    suspend fun getDepartmentById(departmentId: String): CachedDepartmentEntity?

    @Query("SELECT * FROM cached_departments WHERE id IN (:ids)")
    suspend fun getDepartmentsByIds(ids: List<String>): List<CachedDepartmentEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CachedDepartmentEntity>)

    @Query("DELETE FROM cached_departments")
    suspend fun clearAll()
}

@Dao
interface ServiceCacheDao {
    @Query(
        "SELECT * FROM cached_services WHERE departmentId = :departmentId AND isActive = 1 ORDER BY serviceName ASC",
    )
    suspend fun getActiveServicesByDepartment(departmentId: String): List<CachedServiceEntity>

    @Query(
        """
        SELECT s.* FROM cached_services s
        INNER JOIN cached_departments d ON s.departmentId = d.id
        WHERE d.facilityId = :facilityId AND d.isActive = 1 AND s.isActive = 1
        ORDER BY s.serviceName ASC
        """,
    )
    suspend fun getActiveServicesByFacility(facilityId: String): List<CachedServiceEntity>

    @Query("SELECT * FROM cached_services WHERE isActive = 1 ORDER BY serviceName ASC")
    suspend fun getAllActiveServices(): List<CachedServiceEntity>

    @Query("SELECT * FROM cached_services WHERE id = :serviceId LIMIT 1")
    suspend fun getServiceById(serviceId: String): CachedServiceEntity?

    @Query("SELECT * FROM cached_services WHERE id IN (:ids)")
    suspend fun getServicesByIds(ids: List<String>): List<CachedServiceEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CachedServiceEntity>)

    @Query("DELETE FROM cached_services")
    suspend fun clearAll()
}

@Dao
interface QueueSnapshotDao {
    @Query("SELECT * FROM cached_queue_snapshots ORDER BY cachedAtEpochMs DESC")
    fun observeSnapshots(): Flow<List<CachedQueueSnapshotEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CachedQueueSnapshotEntity>)

    @Query("DELETE FROM cached_queue_snapshots")
    suspend fun clearAll()
}
