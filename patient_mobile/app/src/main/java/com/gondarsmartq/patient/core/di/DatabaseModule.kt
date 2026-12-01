package com.gondarsmartq.patient.core.di

import android.content.Context
import androidx.room.Room
import com.gondarsmartq.patient.core.database.DatabaseMigrations
import com.gondarsmartq.patient.core.database.DepartmentCacheDao
import com.gondarsmartq.patient.core.database.FacilityCacheDao
import com.gondarsmartq.patient.core.database.GondarSmartQDatabase
import com.gondarsmartq.patient.core.database.QueueSnapshotDao
import com.gondarsmartq.patient.core.database.ServiceCacheDao
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {

    @Provides
    @Singleton
    fun provideDatabase(@ApplicationContext context: Context): GondarSmartQDatabase =
        Room.databaseBuilder(
            context,
            GondarSmartQDatabase::class.java,
            "gondarsmartq_patient.db",
        )
            .addMigrations(DatabaseMigrations.MIGRATION_1_2)
            .build()

    @Provides
    fun provideFacilityCacheDao(db: GondarSmartQDatabase): FacilityCacheDao = db.facilityCacheDao()

    @Provides
    fun provideDepartmentCacheDao(db: GondarSmartQDatabase): DepartmentCacheDao = db.departmentCacheDao()

    @Provides
    fun provideServiceCacheDao(db: GondarSmartQDatabase): ServiceCacheDao = db.serviceCacheDao()

    @Provides
    fun provideQueueSnapshotDao(db: GondarSmartQDatabase): QueueSnapshotDao = db.queueSnapshotDao()
}
