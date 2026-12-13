# SIT

AI-based student answer analysis and personalized feedback for Software Project Management. React frontend, FastAPI backend, MongoDB persistence, local Ollama vision/text/embedding models and FAISS retrieval.

The app preserves teacher-awarded marks. It does not automatically regrade answers. Teacher dashboards show only each student's name, USN, marks and performance category; personalized reports and chat are private to the student.

A successful `scripts/live-smoke.py` run creates a real local-model demonstration in the separate **DEMO** branch. Generated login details are stored privately in `.runtime/demo-login.json` (gitignored); the public result is `docs/live-smoke-result.json`. This is a synthetic typed-sheet demonstration, not a real student's report.

## Run on Windows

Prerequisites: Python 3.9+ (3.11 recommended for a fresh installation), Node 20.19+ or 22.12+, MongoDB, and local Ollama models. This workspace was tested with Python 3.9 and Node 24. No paid AI API is required. SMTP for password reset uses your own email service and its terms/costs.

```powershell
cd D:\Projects\llm_rag_app
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

Setup creates a virtual environment and `backend/.env` with generated JWT and teacher invitation secrets. Never commit `.env`. A teacher needs the `TEACHER_INVITE_CODE` from that file. Students register with `@sit.ac.in` and a USN beginning with `1SI` or `4SI`.

1. Start MongoDB. An existing Windows MongoDB service can be used. Alternatively, `docker compose up -d` starts a loopback-only MongoDB with a persistent volume.
2. Install/start Ollama and pull your configured models. For a project-local standalone installation and the tested 16 GB RAM profile, run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-local-ai.ps1
```

This downloads the official runtime and approximately 8 GB of models into `.runtime/`. It uses no personal developer account. Set these in `backend/.env`:

```dotenv
LLM_MODEL=qwen3.5:4b
OCR_MODEL=qwen3.5:4b
EMBEDDING_MODEL=nomic-embed-text
```

`qwen3.5:4b` both reads the handwriting and writes the feedback, so models are not swapped in memory. On a real handwritten sheet `qwen2.5vl:3b` got stuck repeating text and invented marks, and `qwen2.5:7b` marked correct statements as wrong; neither is recommended. Change model names in `.env` and pull the same names. Reindex resources if the embedding model changes.

3. Start the app:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

Open **http://localhost:5173**. Use `localhost`, matching `FRONTEND_URL`, for cookie/origin checks. API docs: http://127.0.0.1:8000/docs. Readiness: http://127.0.0.1:8000/api/health. Server logs: `backend/server.log` and `backend/server-error.log`.

Manual startup, in two terminals:

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm run dev
```

Use **one API worker**. Background processing runs inside that process. On restart, interrupted tasks become failed and can be retried. This is a local project application; a multi-instance production deployment needs a durable job queue, shared storage, HTTPS, authenticated MongoDB and stronger operational controls.

## Workflow

1. Register a teacher using the private invitation code.
2. Create Test 1 with branch, semester and the total marks of the paper (50 by default; the questions must add up to at least that). These determine which students see it.
3. Upload question paper, answer scheme and textbook (PDF/DOCX). Wait for each resource to become ready.
4. Edit the question mapping. Use **Draft from uploaded paper & scheme** or enter questions manually. Review labels, maximum marks, topics and marking criteria before saving. Mapping locks after the first student submission.
5. Register a student in the matching branch/semester. Upload an evaluated, multipage PDF.
6. Everything after the upload is automatic: the booklet is read, the teacher's total is copied from the first page, and feedback starts. If the question paper, answer scheme or textbook is missing, the sheet waits and starts by itself when they are ready. Text is split by the question labels written on the sheet. Text before the first label on a page continues the previous answer, and the page says so. Marks come from the cover marks table, and only from rows that add up to the written total; a question with marks but no text is added as unattempted. A page that cannot be read gets a warning and the rest of the sheet is kept. Leave unreadable marks blank.
7. The student can use **Correct answers or marks** to fix anything that was read wrongly and run the analysis again. If no question label is recognised, the student is asked to match the text first. Each answer retrieves course-specific passages from all three primary resource types and receives structured feedback. Existing completed results are reused.
8. The student sees the feedback, the topics to focus on before the next test, and the AI study assistant on the dashboard, which answers from all of that student's own completed reports.
9. The teacher sees name, USN, total marks and category per test as soon as a booklet is read. **Average** is within 5 percentage points of that test's class average (`AVERAGE_BAND` in `main.py`); higher is **Above Average**, lower is **Below Average**. The table also says where a total came from: read from the first page, added up from question marks, or entered by the student. A first-page total that could not be cross-checked is shown but left out of the average. Unknown marks are never treated as zero.

Upload a new resource and wait for it to index before deleting an old version. Historical reports retain their original source excerpts. Replacing a resource does not silently alter previous reports.

## What is implemented

- College registration validation, bcrypt password hashing, JWT in HttpOnly SameSite cookies, session revocation, role/ownership/cohort checks, teacher invitation, email reset tokens and auth rate limiting.
- Teacher test/resource management, model-assisted editable question scheme, PDF/DOCX processing and automatic student resource visibility.
- Local vision transcription of each handwritten PDF page, page ordering, uncertain-span prompts, editable question mapping and marks confirmation.
- Persistent chunk embeddings in MongoDB, FAISS cosine search, course filtering, source-diverse retrieval, page/section references and structured per-answer feedback. Correct/incorrect findings require exact student and source quotations; a second model pass audits consistency and unverified quotation output is rejected.
- Private evaluation history, private RAG chat, student learning topics, charts, and class-average performance categories for teachers.
- Duplicate-file detection, cached analysis, explicit retry paths and restart recovery.
- Optional ridge-regression prediction training with student/time-separated evaluation, a last-score baseline and an eligibility gate. See [prediction setup](docs/prediction.md); no real model is trained without your historical dataset.
- Responsive interface, meaningful empty/error/loading states, printable reports, sample fixtures, tests and documentation.

## Limits and acceptance status

- **Prediction is intentionally unavailable** until an appropriate historical dataset and an evaluated predictive model exist. The app shows observed scores, topic frequencies and study recommendations. It does not invent future marks or present a two-test trend as a validated prediction.
- **Real handwritten accuracy is not certified.** Actual evaluated answer sheets, question papers, schemes and textbooks must be supplied for acceptance testing. Synthetic typed fixtures only verify integration. Vision models can misread text, diagrams and marks even when they fail to flag uncertainty; students should check the text and total that were read.
- Marks are copied from the uploaded booklet, not from college records. The teacher dashboard labels any total that a student entered or changed.
- Retrieved source passages are visible evidence supplied to the model, not a guarantee of claim-level citation correctness. DOCX references are section positions; PDF numbers are file-page positions, which may differ from printed numbers.
- This version is scoped to one subject, with branch/semester cohorts. Subject expansion and formal cohort enrollment need an additional administration model.
- SMTP must be configured to deliver reset emails. Without it, reset requests return a clear configuration error. Tokens are never returned to the browser or server logs.
- GitHub publication requires your chosen repository/account. No remote repository is created or published by this code. Everything remains editable locally.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
cd frontend
npm run build
npx playwright install chromium ffmpeg
npx playwright test
```

API tests isolate the database using mongomock and substitute model calls to test application behavior, not AI accuracy. Browser tests use the running app and create clearly labeled demo users/tests. See [testing](docs/testing.md) for real-document acceptance checks and measured results.

Sample PDF regeneration (optional): `pip install "reportlab>=4.2,<5"`, then `.venv\Scripts\python.exe scripts\make-samples.py`. Samples are original typed fixtures under `output/pdf/`, not actual SIT examination content. `scripts/make-booklets.py` creates three booklets with a first-page marks table (14, 9 and 4 out of 15) to show all three categories. `scripts/make-booklets-50.py` creates a complete 50-mark set (45, 30 and 15) in `output/pdf-50-marks/`.

## Project map

| Location | Responsibility |
| --- | --- |
| `backend/app/main.py` | REST routes, authorization, file validation, dashboard aggregation |
| `backend/app/security.py` | Passwords, sessions, JWT, role dependencies |
| `backend/app/models.py` | Request and AI feedback schemas |
| `backend/app/ai.py` | Ollama integration, OCR, chunking, embeddings and FAISS retrieval |
| `backend/app/sheet.py` | Question splitting and marks-table checks for answer sheets |
| `backend/app/jobs.py` | Resource indexing, transcription, answer analysis and failure states |
| `backend/app/db.py` | MongoDB indexes and interrupted-job recovery |
| `backend/app/prediction.py` | Validated optional model loading and experimental forecasts |
| `scripts/train-prediction.py` | Historical-data training, temporal/student split and MAE/RMSE evaluation |
| `frontend/src/main.jsx` | Student/teacher screens and workflows |
| `frontend/src/style.css` | Responsive visual system and print layout |
| `docs/architecture.md` | Architecture, database schema and API map |

Implementation references: [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md), [structured outputs](https://ollama.com/blog/structured-outputs), [Windows standalone runtime](https://github.com/ollama/ollama/blob/main/docs/windows.mdx), [Qwen 3.5 models](https://ollama.com/library/qwen3.5), [FastAPI authentication](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/).
