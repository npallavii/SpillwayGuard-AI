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

## Online deployment (Render)
A single Docker web service serves the compiled React frontend and FastAPI API on the same HTTPS origin. The included Blueprint (render.yaml) provisions a free web service and free PostgreSQL database in Singapore, with private database networking and generated secrets. A cloud-specific NumPy/h5py inference engine reads the original Keras weights directly, avoiding the large TensorFlow runtime. It was checked against TensorFlow on all 1,000 dataset records; see TEST_RESULTS.md.

1. Connect this repository to Render and create a Blueprint using render.yaml. Review the plan before applying it. The included plans are free; confirm quotas and current terms at https://render.com/docs/free.
2. After deployment, open the service Environment page in your own Render dashboard to access or replace the generated ADMIN_PASSWORD and ENGINEER_PASSWORD. Use the usernames admin and engineer. Keep both passwords private. Never commit environment secrets.
3. Monitor build/health logs. GET /api/health must report PostgreSQL and production:true. Verify login, both model modes, explanation, report, and persisted history. The actual deployed memory usage has not yet been verified.
4. Share the verified HTTPS hostname only after testing. A free web service sleeps after idle time and cold starts can take about a minute. Free PostgreSQL expires after 30 days; export important records before expiration. This is not a permanent free production deployment. Check billing/usage limits.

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
