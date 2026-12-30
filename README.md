# SpillwayGuard AI
Research prototype: GRU-based pothole-depth estimation for the synthetic Nagarjuna Sagar spillway dataset. This repository contains the application source for real inference, a React/TypeScript UI and FastAPI backend. The actual trained model files and synthetic Excel dataset are separate artifacts unless their publication has been approved. No model retraining or AI service keys are required.

## Windows / VS Code: easiest local start
1. Open the **SpillwayGuard-AI** folder in VS Code. If the models and dataset are missing, copy the three Keras files and four preprocessing files from the project ZIP into models/ and the original dataset.xlsx into data/ before starting.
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

## Online deployment (not automatically published)
A single Docker web service serves both the compiled React frontend and FastAPI API on the same HTTPS origin. This avoids frontend/backend CORS problems. PostgreSQL can be hosted by Neon or another provider. A dedicated CPU service with adequate RAM (start with 2 GB or more and test actual usage) is recommended for TensorFlow and attribution calculations; free resource tiers may not work.

1. Create a PostgreSQL database in your chosen hosting account. Copy its secure connection string; never commit it.
2. Push the contents to your Git repository. Only publish model/data artifacts with permission from the project team.
3. Create a Docker web service in your hosting account (e.g. Render) pointing at the repository and root Dockerfile. The included render.yaml is a deployment template, not an active deployment. Select a plan you approve independently; no paid plan is automatically purchased.
4. Set APP_ENV=production, DATABASE_URL (your PostgreSQL connection string, with TLS options as provided), APP_SECRET (random 32+ characters), ADMIN_PASSWORD and ENGINEER_PASSWORD (unique, strong 12+ character passwords). Hosting injects PORT. Never put secrets in Git.
5. Deploy and monitor build/health logs. GET /api/health must report PostgreSQL and production:true. Verify login, both model modes, explanation, report, and persisted history; check resource usage.
6. Share the verified HTTPS hostname only after login and functionality tests. This package does not contain hosted account credentials or a fabricated public URL.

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
