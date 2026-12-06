# JIBONMESH - step-by-step setup (Windows commands; macOS/Linux differences are noted)

## 0. Install once
1. Python 3.11 or 3.12 (tick "Add Python to PATH") - https://www.python.org
2. Node.js 20 LTS - https://nodejs.org
3. Flutter SDK + Android Studio (with Android SDK) - https://docs.flutter.dev/get-started/install/windows/mobile
   Then run `flutter doctor` and fix everything it marks with a red cross (accept Android licenses: `flutter doctor --android-licenses`).
4. At least 1 Android phone (3 for the real relay test). Turn on Developer options and USB debugging.

Unzip the project. Below, `jibonmesh` is the unzipped folder. Open a terminal in it.

## 1. Backend + AI (FastAPI)
```
cd backend
python -m venv .venv
.venv\Scripts\activate            (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            (macOS/Linux: cp .env.example .env)
cd ..
python ai\generate_dataset.py     (creates ai/data/messages.csv)
python ai\train_classical.py      (trains 4 algorithms, saves the best into backend/models, writes tables to ai/reports)
cd backend
python -m pytest                  (should say: 10 passed)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Before starting the backend, fill in `SECRET_KEY`, `SYNC_API_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `backend/.env`. Use unique values; generate 32-byte random hex values for `SECRET_KEY` and `SYNC_API_KEY` with `openssl rand -hex 32`. Keep this file local and do not commit it.
Check: open http://localhost:8000/docs and http://localhost:8000/api/health.
If you skip the training step the server still works (keyword rules are used instead of trained models).
If PowerShell blocks the activate script: `Set-ExecutionPolicy -Scope Process Bypass`, then activate again.
Keep this terminal open.

## 2. Dashboard (Next.js) - new terminal
```
cd dashboard
copy .env.local.example .env.local
npm install
npm run dev
```
Open http://localhost:3000 and sign in with the `ADMIN_USERNAME` and `ADMIN_PASSWORD` values from `backend/.env`.

## 3. Mobile app (Flutter) - new terminal
```
python mobile\tools\build_project.py
cd mobile\app
flutter pub get
flutter devices                   (your phone must be listed)
flutter run
```
The script runs `flutter create`, copies the app code, adds the Android permissions and sets minSdk 26.
To make an APK for the other phones: `flutter build apk --release`, then install
`mobile\app\build\app\outputs\flutter-apk\app-release.apk` on each phone.

### Connect the app to the server
Phone and computer must be on the same Wi-Fi.
1. Find your computer's IP: `ipconfig` -> "IPv4 Address", for example 192.168.0.105.
2. Allow port 8000 in Windows Firewall (Private networks) if the phone cannot reach the server.
3. In the app: Settings -> Server address = `http://192.168.0.105:8000` -> Save.
   (On the Android emulator the default `http://10.0.2.2:8000` already works.)
4. In Settings, enter a device API key matching `SYNC_API_KEY` in `backend/.env`.

## 4. Try the whole flow
1. Open the app on the phone, allow Location and "Nearby devices" permissions. Home screen shows "Relay is ON".
2. Tap SOS, pick Medical, write "mother is sick, 3 people, need doctor urgently", tap Send SOS.
3. Within seconds the request appears on the dashboard, sorted by urgency, with AI category/urgency.
   Select it, change category/urgency, set a team and status, press Save changes.

## 5. Test the real offline relay (needs 3 phones: A, B, C)
1. Install the app on all three; allow permissions; Bluetooth, Wi-Fi and Location ON on each.
2. Place A and B close together, B and C close together, but A and C out of range of each other.
3. Only C gets the server address and internet (Wi-Fi); A and B stay offline.
4. Send an SOS on A. B and then C show it in the Messages tab (hop 2).
5. C uploads it automatically and it appears on the dashboard once (see docs/TEST_PLAN.md for the full list).

## Optional: Docker (database with PostGIS + backend + dashboard)
Install Docker Desktop, copy the root `.env.example` to `.env`, fill in all blank credential values with unique values, then run `docker compose up --build`.

## Troubleshooting
| Problem | Fix |
|---|---|
| `flutter pub get` reports a version conflict | Copy the message; run `flutter pub upgrade` and try again; update Flutter with `flutter upgrade` |
| Gradle error about minSdk / manifest merger | Run `python mobile\tools\build_project.py --skip-create` again; check minSdk is 26 in `mobile/app/android/app/build.gradle(.kts)` |
| "Cleartext HTTP traffic not permitted" | The script adds `android:usesCleartextTraffic="true"` to AndroidManifest.xml; check it is there (or use HTTPS) |
| Phones do not find each other | Same app on all phones; Location, Bluetooth, Wi-Fi ON; all permissions allowed; keep the app open; on Xiaomi/Oppo/Vivo/Huawei turn off battery optimisation for the app; wait up to a minute |
| "No connection to the server" | Backend started with `--host 0.0.0.0`; correct IP; same Wi-Fi; firewall allows port 8000 |
| "Server refused the API key" | Device API key in app Settings must equal `SYNC_API_KEY` in backend/.env |
| Dashboard says it cannot reach the server | `NEXT_PUBLIC_API_URL` in dashboard/.env.local, restart `npm run dev`; `CORS_ORIGINS` in backend/.env must include the dashboard address |
| Map is grey | Map tiles need internet on the computer opening the dashboard |
