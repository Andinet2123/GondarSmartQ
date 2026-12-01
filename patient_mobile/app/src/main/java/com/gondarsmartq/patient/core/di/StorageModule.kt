package com.gondarsmartq.patient.core.di

import com.gondarsmartq.patient.core.datastore.AndroidKeystoreTokenCipher
import com.gondarsmartq.patient.core.datastore.KeystoreEncryptedTokenStorage
import com.gondarsmartq.patient.core.datastore.TokenCipher
import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.data.repositories.AppointmentRepositoryImpl
import com.gondarsmartq.patient.data.repositories.AuthRepositoryImpl
import com.gondarsmartq.patient.data.repositories.ClinicRepositoryImpl
import com.gondarsmartq.patient.data.repositories.PreferencesRepositoryImpl
import com.gondarsmartq.patient.data.repositories.SystemHealthRepositoryImpl
import com.gondarsmartq.patient.domain.repositories.AppointmentRepository
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.repositories.ClinicRepository
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import com.gondarsmartq.patient.domain.repositories.SystemHealthRepository
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
abstract class StorageAndRepositoryModule {

    @Binds
    @Singleton
    abstract fun bindTokenCipher(
        impl: AndroidKeystoreTokenCipher,
    ): TokenCipher

    @Binds
    @Singleton
    abstract fun bindTokenStorage(
        impl: KeystoreEncryptedTokenStorage,
    ): TokenStorage

    @Binds
    @Singleton
    abstract fun bindSystemHealthRepository(
        impl: SystemHealthRepositoryImpl,
    ): SystemHealthRepository

    @Binds
    @Singleton
    abstract fun bindPreferencesRepository(
        impl: PreferencesRepositoryImpl,
    ): PreferencesRepository

    @Binds
    @Singleton
    abstract fun bindAuthRepository(
        impl: AuthRepositoryImpl,
    ): AuthRepository

    @Binds
    @Singleton
    abstract fun bindClinicRepository(
        impl: ClinicRepositoryImpl,
    ): ClinicRepository

    @Binds
    @Singleton
    abstract fun bindAppointmentRepository(
        impl: AppointmentRepositoryImpl,
    ): AppointmentRepository
}
