package com.gondarsmartq.patient.core.database

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        CachedFacilityEntity::class,
        CachedDepartmentEntity::class,
        CachedServiceEntity::class,
        CachedQueueSnapshotEntity::class,
    ],
    version = 2,
    exportSchema = true,
)
abstract class GondarSmartQDatabase : RoomDatabase() {
    abstract fun facilityCacheDao(): FacilityCacheDao
    abstract fun departmentCacheDao(): DepartmentCacheDao
    abstract fun serviceCacheDao(): ServiceCacheDao
    abstract fun queueSnapshotDao(): QueueSnapshotDao
}
