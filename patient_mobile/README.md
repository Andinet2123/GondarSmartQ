# GondarSmartQ — Patient Android Application (Phase 4.1 Foundation)

Native Android patient companion application for **GondarSmartQ — AI-Based Clinic Queue and Appointment System with Waiting-Time Prediction and SMS Fallback for Gondar Health Facilities**.

> **Architecture & Scope Boundary:** All patient network requests communicate exclusively with `core_backend` (`/api/v1/...`). This app never calls `ai_service` or any SMS gateway directly, never commits credentials/secrets, and does not simulate fake patient or clinic records in Phase 4.1.

---

## 1. Technology Stack & Versions

Managed centrally in [`gradle/libs.versions.toml`](gradle/libs.versions.toml):

| Category | Choice | Version |
|---|---|---|
| Language | Kotlin | `2.0.21` |
| Android Gradle Plugin | AGP | `8.7.3` |
| Gradle Wrapper Target | Gradle | `8.11.1` |
| SDK Targets | `minSdk` 26 · `compileSdk` 35 · `targetSdk` 35 | Android 8.0 – 15 |
| UI Framework | Jetpack Compose + Material 3 | Compose BOM `2024.12.01` |
| Navigation | Navigation Compose | `2.8.5` |
| Dependency Injection | Hilt + KSP (`hilt-navigation-compose`, `hilt-work`) | `2.52` / KSP `2.0.21-1.0.28` |
| Networking | Retrofit + OkHttp + Kotlinx Serialization Converter | `2.11.0` / `4.12.0` / `1.7.3` |
| Async | Kotlin Coroutines & Flow | `1.9.0` |
| Persistence | Room + Jetpack Preferences DataStore + Android Keystore AES-GCM | `2.6.1` / `1.1.1` |
| Background Work | WorkManager | `2.10.0` |
| Testing | JUnit 4, Coroutines Test, OkHttp MockWebServer, Compose UI Test | `4.13.2` |

---

## 2. Environment Setup & Local JDK / SDK Configuration (Windows)

This project uses **Gradle 8.11.1**, **Android Gradle Plugin 8.7.3**, and **Kotlin 2.0.21**, which require **JDK 17** (or JDK 21). If the workstation's default system `java` is a newer version (e.g. JDK 27), leave the global JDK untouched and configure `JAVA_HOME` locally per terminal session:

```powershell
# Configure JDK 17 locally in PowerShell without altering global PATH or JDK 27
$env:JAVA_HOME = "$env:USERPROFILE\.jdks\temurin-17"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
```

Required Android SDK components (installed via official Android Command-line Tools):
- `platforms;android-35`
- `build-tools;35.0.0` (AGP `8.7.3` also automatically provisions `build-tools;34.0.0`)
- `platform-tools` (`adb`)
- `cmdline-tools;latest`

Machine-specific SDK path is stored in **git-ignored** `patient_mobile/local.properties`:
```properties
sdk.dir=C\:\\Users\\<USER>\\AppData\\Local\\Android\\Sdk
```

The official **Gradle 8.11.1 Wrapper** (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle/wrapper/gradle-wrapper.properties`) is committed and verified.

---

## 3. Running Locally Against Core Backend

### Start Core Backend
```powershell
cd C:\Projects\gondarsmartq\core_backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

### Android Emulator Connection
Debug builds default `BuildConfig.API_BASE_URL` to **`http://10.0.2.2:8001/`**, which maps the Android Emulator loopback directly to `127.0.0.1:8001` on your Windows host.

### Physical Android Device Connection
Option A (Recommended over USB — keeps strict local cleartext allowlist):
```powershell
adb reverse tcp:8001 tcp:8001
```
Then open **Profile & Settings** inside the debug app and save Debug Server URL: `http://127.0.0.1:8001/`.

Option B (Build-time via untracked `patient_mobile/local.properties`):
Add `GONDAR_API_BASE_URL=https://your-dev-tunnel-or-host/` (use HTTPS or configure debug domain security config explicitly for a LAN IP).

---

## 4. Verification Commands

Run in PowerShell after setting local `$env:JAVA_HOME`:

```powershell
cd C:\Projects\gondarsmartq\patient_mobile
$env:JAVA_HOME = "$env:USERPROFILE\.jdks\temurin-17"
.\gradlew.bat --version
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
# Instrumentation tests (requires an attached Android emulator or USB device):
.\gradlew.bat :app:connectedDebugAndroidTest
```

---

## 5. Additional Documentation

- [Android Architecture Guide](docs/ANDROID_ARCHITECTURE.md)
- [Backend API Integration Plan](docs/API_INTEGRATION_PLAN.md)
