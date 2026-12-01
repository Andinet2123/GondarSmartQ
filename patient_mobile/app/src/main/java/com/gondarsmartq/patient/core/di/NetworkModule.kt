package com.gondarsmartq.patient.core.di

import com.gondarsmartq.patient.BuildConfig
import com.gondarsmartq.patient.core.common.AppConstants
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.core.network.AppointmentApiService
import com.gondarsmartq.patient.core.network.AuthApiService
import com.gondarsmartq.patient.core.network.AuthInterceptor
import com.gondarsmartq.patient.core.network.ClinicApiService
import com.gondarsmartq.patient.core.network.DynamicBaseUrlInterceptor
import com.gondarsmartq.patient.core.network.HealthApiService
import com.gondarsmartq.patient.core.network.NotificationApiService
import com.gondarsmartq.patient.core.network.QueueApiService
import com.gondarsmartq.patient.core.network.TokenAuthenticator
import com.gondarsmartq.patient.core.network.TokenRefreshApiService
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Qualifier
import javax.inject.Singleton

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class RefreshOkHttpClient

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class RefreshRetrofit

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    @Provides
    @Singleton
    fun provideJson(): Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        isLenient = false
    }

    @Provides
    @Singleton
    fun provideDynamicBaseUrlInterceptor(
        baseUrlHolder: ApiBaseUrlHolder,
    ): DynamicBaseUrlInterceptor = DynamicBaseUrlInterceptor(baseUrlHolder)

    private fun buildDebugHeadersLogger(): HttpLoggingInterceptor = HttpLoggingInterceptor().apply {
        level = HttpLoggingInterceptor.Level.HEADERS
        redactHeader("Authorization")
        redactHeader("Cookie")
        redactHeader("Set-Cookie")
    }

    @Provides
    @Singleton
    @RefreshOkHttpClient
    fun provideRefreshOkHttpClient(
        dynamicBaseUrlInterceptor: DynamicBaseUrlInterceptor,
    ): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(AppConstants.CONNECT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .readTimeout(AppConstants.READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .writeTimeout(AppConstants.WRITE_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .callTimeout(AppConstants.CALL_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .addInterceptor(dynamicBaseUrlInterceptor)

        if (BuildConfig.DEBUG) {
            builder.addInterceptor(buildDebugHeadersLogger())
        }
        return builder.build()
    }

    @Provides
    @Singleton
    @RefreshRetrofit
    fun provideRefreshRetrofit(
        @RefreshOkHttpClient okHttpClient: OkHttpClient,
        json: Json,
        baseUrlHolder: ApiBaseUrlHolder,
    ): Retrofit {
        return Retrofit.Builder()
            .baseUrl(baseUrlHolder.activeBaseUrl())
            .client(okHttpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
    }

    @Provides
    @Singleton
    fun provideTokenRefreshApiService(
        @RefreshRetrofit refreshRetrofit: Retrofit,
    ): TokenRefreshApiService = refreshRetrofit.create(TokenRefreshApiService::class.java)

    @Provides
    @Singleton
    fun provideOkHttpClient(
        authInterceptor: AuthInterceptor,
        tokenAuthenticator: TokenAuthenticator,
        dynamicBaseUrlInterceptor: DynamicBaseUrlInterceptor,
    ): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(AppConstants.CONNECT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .readTimeout(AppConstants.READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .writeTimeout(AppConstants.WRITE_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .callTimeout(AppConstants.CALL_TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .addInterceptor(dynamicBaseUrlInterceptor)
            .addInterceptor(authInterceptor)
            .authenticator(tokenAuthenticator)

        if (BuildConfig.DEBUG) {
            builder.addInterceptor(buildDebugHeadersLogger())
        }
        return builder.build()
    }

    @Provides
    @Singleton
    fun provideRetrofit(
        okHttpClient: OkHttpClient,
        json: Json,
        baseUrlHolder: ApiBaseUrlHolder,
    ): Retrofit {
        return Retrofit.Builder()
            .baseUrl(baseUrlHolder.activeBaseUrl())
            .client(okHttpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
    }

    @Provides
    @Singleton
    fun provideHealthApiService(retrofit: Retrofit): HealthApiService =
        retrofit.create(HealthApiService::class.java)

    @Provides
    @Singleton
    fun provideAuthApiService(retrofit: Retrofit): AuthApiService =
        retrofit.create(AuthApiService::class.java)

    @Provides
    @Singleton
    fun provideClinicApiService(retrofit: Retrofit): ClinicApiService =
        retrofit.create(ClinicApiService::class.java)

    @Provides
    @Singleton
    fun provideAppointmentApiService(retrofit: Retrofit): AppointmentApiService =
        retrofit.create(AppointmentApiService::class.java)

    @Provides
    @Singleton
    fun provideQueueApiService(retrofit: Retrofit): QueueApiService =
        retrofit.create(QueueApiService::class.java)

    @Provides
    @Singleton
    fun provideNotificationApiService(retrofit: Retrofit): NotificationApiService =
        retrofit.create(NotificationApiService::class.java)
}
