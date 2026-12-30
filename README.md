# SpillwayGuard AI
Research prototype: GRU-based pothole-depth estimation for the synthetic Nagarjuna Sagar spillway dataset. This repository contains the submitted trained models and fitted preprocessing objects, real inference, a React/TypeScript UI and FastAPI backend. No model retraining or AI service keys are required.

## Windows / VS Code: easiest local start
1. Extract the ZIP completely, open the **SpillwayGuard-AI** folder in VS Code.
2. Install Python 3.12 (with py launcher) and Node.js 22 LTS. Open the integrated PowerShell.
3. Run `powershell -ExecutionPolicy Bypass -File .\setup.ps1` (one-time; downloads dependencies).
4. Run `powershell -ExecutionPolicy Bypass -File .\start.ps1`.
5. Open http://127.0.0.1:8000 (API docs: http://127.0.0.1:8000/docs).
6. When the startup script prompts, choose two different passwords of at least 12 characters. Sign in as **engineer** or **admin** using your chosen password. Admin sees all saved assessments; engineer sees only their own. The local server binds to loopback. No passwords are stored in this public repository.
Local quick start persists records in SQLite at backend/local.db. For the requested PostgreSQL stack use Docker Compose below, or set DATABASE_URL to your connected PostgreSQL server before starting. No default database is created remotely.

## Full local PostgreSQL stack (Docker Desktop)
From the project root, run `docker compose up --build`. App: http://127.0.0.1:8000. This creates a PostgreSQL 16 volume and the assessment table automatically. First copy .env.example to .env and set all four values. Choose an alphanumeric database password (to avoid URL escaping), a random 32+ character secret and two unique passwords of at least 12 characters. Never commit .env. Stop with Ctrl+C or `docker compose down`; volume remains. No need to install Python/Node separately for Docker mode.

## Developer mode
Run setup.ps1 and set ADMIN_PASSWORD and ENGINEER_PASSWORD as private environment variables first, then in one terminal `cd backend; ..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`. In another terminal `cd frontend; npm run dev`. Open http://127.0.0.1:5173. Vite proxies the API. Restart the API after changing environment variables.

## Online deployment (Render + Neon PostgreSQL)
The project uses one Render Docker web service for React, FastAPI and the original trained models, and a separate Neon PostgreSQL database in Singapore. Live project: https://spillwayguard-ai-41s9.onrender.com. A cloud-specific NumPy/h5py inference engine reads the original Keras weights directly; see TEST_RESULTS.md.

1. To reproduce hosting, create a Neon PostgreSQL project on the Free plan and obtain its secure connection string. Select the free plan; review the current quotas at https://neon.com/docs/introduction/plans.
2. Create a Render Blueprint using render.yaml. It provisions only the web service; supply the Neon connection string for DATABASE_URL through Render's secure environment settings, never Git. For existing deployments, update DATABASE_URL on the service Environment page. Review plans before applying them.
3. Keep APP_SECRET, ADMIN_PASSWORD and ENGINEER_PASSWORD private. The admin and engineer usernames remain unchanged. The application initializes the assessment table at startup.
4. Check /api/health, login, both model modes, reports and persisted assessment history. The existing project's Blueprint auto-sync is disabled so that infrastructure changes require review.
5. Render free services sleep when idle and may take around a minute to start. Neon Free retains data while compute sleeps, subject to its plan limits; no free provider promises permanent uptime. Back up important assessment records regularly.

## Behavior and limitations
- 12-feature regression: latest exported metrics MAE 0.1992457 m, RMSE 0.2427621 m, R² 0.7936409. The original notebook metrics remain in the historical comparison file.
- 14-feature regression: notebook MAE 0.1581120 m, RMSE 0.1957600 m, R² 0.8658132. Requires measured pothole length and width.
- Separate 12-feature severity classifier: notebook accuracy 82.5%; test data contained 107 High and 93 Moderate, zero Critical and Low. Classification must not be treated as an engineering safety decision.
- Feature attribution is an approximate interventional Shapley/SHAP calculation with 24 permutations and 8 training-background rows, not the original notebook's global SHAP figure.
- Dataset ranges are training-data ranges, not safety thresholds; out-of-range inputs are flagged. The GRU expects one timestep, so this is tabular depth estimation, not demonstrated temporal forecasting.
- Block index is conceptual; no real dam condition/coordinates/sensor feed are implied.
- The two accounts are operator-configured fixed roles, not a full enterprise identity-management system. Local accounts are for demo only. Assessments and manual inspection-review notes persist; batch outputs are exported separately.
- Source code carries original uploaded Keras files and pickle objects. Only use trusted model artifacts. Do not load arbitrary uploaded pickles.
- An estimated depth or severity is for research review only. No maintenance action, closure, safety certification or real-world deterioration claim should be made from this prototype.

## API routes
POST /api/login, GET /api/health, GET /api/stats, POST /api/predict, POST /api/batch?mode=12, GET /api/history, GET /api/report/{id}, POST /api/review/{id}. Login returns bearer token; authenticated endpoints require Authorization: Bearer TOKEN. The React UI provides these automatically.
