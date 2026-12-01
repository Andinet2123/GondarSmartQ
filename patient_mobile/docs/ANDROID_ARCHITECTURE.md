# GondarSmartQ Android Architecture (Phase 4.1)

## 1. Architectural Style

`patient_mobile` follows **Clean-inspired MVVM + Repository Pattern** with unidirectional state flow (`StateFlow<UiState>`) in Jetpack Compose:

```text
Compose Screen  ──calls──▶  ViewModel (@HiltViewModel)
      ▲                           │
      │ observes StateFlow        │ invokes
      │                           ▼
  UiState                     UseCase / Repository Interface (domain/)
                                  │
                                  ▼
                          RepositoryImpl (data/)
                         ┌────────┴─────────┐
                         ▼                  ▼
              RemoteDataSource       LocalDataSource
            (Retrofit / OkHttp)   (Keystore / DataStore / Room)
```

---

## 2. Package Structure (`com.gondarsmartq.patient`)

| Package | Responsibility |
|---|---|
| `core/common/` | Constants (`Africa/Addis_Ababa`, timeouts), `AppResult` / `AppError`, Ethiopian phone/email/password `InputValidators`, `DateTimeFormatterUtil` |
| `core/network/` | `NetworkConfig` URL validator, `ApiErrorParser` (FastAPI `detail` + Pydantic 422 parser), `AuthInterceptor`, `TokenAuthenticator` (Phase 4.1 skeleton), `DynamicBaseUrlInterceptor`, Retrofit interfaces |
| `core/datastore/` | `TokenStorage` interface, hardware-backed `KeystoreEncryptedTokenStorage` (AES-256-GCM), `UserPreferencesDataStore` (onboarding & debug URL flags only) |
| `core/database/` | `GondarSmartQDatabase` (Room) with `CachedFacilityEntity` & `CachedQueueSnapshotEntity` DAOs prepared for offline resilience |
| `core/navigation/` | `ScreenRoute` definitions and `GondarSmartQNavHost` connecting all 12 destinations |
| `core/ui/` | Healthcare Material 3 `Color`, `Type`, `Shape`, `GondarSmartQTheme`, and reusable loading/empty/error/notice components |
| `core/di/` | Hilt `@Module` providers (`NetworkModule`, `StorageAndRepositoryModule`, `DatabaseModule`) |
| `data/` | Kotlinx Serialization DTOs aligned with `core_backend` OpenAPI, `RemoteHealthDataSource`, `PreferencesLocalDataSource`, repository implementations |
| `domain/` | Pure domain snapshots, repository contracts, `CheckBackendHealthUseCase`, onboarding use cases |
| `features/*/` | Feature packages: `splash`, `onboarding`, `authentication` (`LoginScreen`, `RegisterScreen`), `home`, `appointments`, `queue`, `notifications`, `profile` |
| `workers/` | `QueueSyncWorkerPlaceholder` (`@HiltWorker`) prepared for Phase 4.4 reconciliation |

---

## 3. Notable Decisions & Deviations from Suggested Skeleton

1. **Dedicated `core/di/` package added:** Hilt `@Module` definitions sit in `core/di/` rather than mixing DI wiring inside `core/network/` or `core/database/` so production vs. unit-test modules stay cleanly separated.
2. **Direct `AndroidKeyStore` AES-GCM (`KeystoreEncryptedTokenStorage`) instead of deprecated `security-crypto` alpha:** `androidx.security:security-crypto` remains deprecated/alpha. Implementing `TokenStorage` via standard API 26+ `AndroidKeyStore` AES-256-GCM avoids alpha crypto dependencies while keeping keys hardware-backed and excluded from backup (`backup_rules.xml` / `data_extraction_rules.xml`).
3. **KSP instead of KAPT:** Both Hilt (`2.52`) and Room (`2.6.1`) use Kotlin Symbol Processing (`2.0.21-1.0.28`) for faster builds under Kotlin `2.0.21`.

---

## 4. Security & Privacy Controls Prepared in Phase 4.1

- `allowBackup="false"` + explicit `backup_rules.xml` and `data_extraction_rules.xml` exclude shared preferences & Room DB from cloud/device transfers.
- Release builds enforce `cleartextTrafficPermitted="false"` with default system TLS validation (never trusting all certificates).
- Debug HTTP cleartext is restricted strictly to loopback hosts (`10.0.2.2`, `127.0.0.1`, `localhost`).
- `HttpLoggingInterceptor` runs ONLY in `BuildConfig.DEBUG` at `Level.HEADERS` with `Authorization`, `Cookie`, and `Set-Cookie` redacted so JWTs and PII never reach Logcat.
- Minimal permissions declared: `INTERNET` and `ACCESS_NETWORK_STATE` only.
