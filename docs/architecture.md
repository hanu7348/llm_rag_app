# Architecture

```mermaid
flowchart LR
  T[Teacher browser] --> UI[React + Vite]
  S[Student browser] --> UI
  UI -->|HttpOnly JWT cookie / REST| API[FastAPI]
  API --> AUTH[Role + ownership + cohort checks]
  AUTH --> DB[(MongoDB)]
  AUTH --> FILES[Private local PDF / DOCX storage]
  API --> JOBS[Background document tasks]
  JOBS --> PARSE[PDF text / DOCX extraction]
  JOBS --> OCR[Ollama vision OCR per page]
  OCR --> TOTAL[First-page total and per-question answers]
  TOTAL --> AGG
  TOTAL --> RAG
  REVIEW[Optional student correction]
  PARSE --> CHUNK[1700-character passages / 300 overlap]
  CHUNK --> EMBED[Ollama embedding model]
  EMBED --> DB
  REVIEW --> RAG[FAISS search filtered to assigned test]
  DB --> RAG
  RAG --> LLM[Ollama structured answer analysis]
  LLM --> REPORT[Private report + source excerpts]
  REPORT --> DB
  DB --> AGG[Teacher view: marks and categories]
  DB --> CHAT[Owner-only contextual study chat]
```

Only localhost ports are used by the supplied startup commands. Resource documents are accessible to the owning teacher and matching student cohort; answer sheets and private reports are accessible only to the submitting student. Teacher dashboards never return report bodies or chat histories. The original source file path is not returned by APIs.

## MongoDB collections

All primary identifiers are UUID strings, except session IDs and hashed reset tokens. Dates are stored as BSON dates.

| Collection | Important fields | Indexes / lifecycle |
| --- | --- | --- |
| users | `_id`, name, email, password_hash, role, USN, branch, semester, department | Unique email; unique sparse USN |
| sessions | `_id` (JWT jti), user_id, expires_at | Expiry TTL; logout/reset revoke sessions |
| reset_tokens | `_id` (SHA-256 token digest), user_id, expires_at | 20-minute TTL; atomic single use |
| tests | `_id`, owner, subject, title, branch, semester, questions[] | Question map immutable after submissions |
| resources | `_id`, test_id, owner, kind, path, filename, SHA-256, status, page_count, chunk_count | test_id + kind; processing / ready / failed |
| chunks | `_id`, resource_id, page, text, vector, embedding_model | resource_id; vectors persist across restarts |
| submissions | `_id`, owner, test_id, path, SHA-256, pages[], answers[], marks_confirmed, report[], totals, timestamps | Unique owner + test + SHA-256 |
| chats | `_id`, owner, submission_id, question, response, sources[], created_at | owner + submission_id |

`questions[]`: number, text, max_marks, expected_answer, topic. `answers[]`: number, text, nullable teacher_marks, page_numbers. Each report entry stores a question snapshot, student answer, validated feedback fields, and exact retrieved passages. Sources remain reviewable after resource deletion.

State transitions:

```mermaid
stateDiagram-v2
  [*] --> processing: PDF uploaded
  processing --> analyzing: Answers recognised, resources ready
  processing --> waiting: Resources not ready
  processing --> review: No question label recognised
  waiting --> analyzing: Last required resource indexed
  complete --> reviewed: Student corrects text or marks
  processing --> failed: OCR unavailable / invalid result
  review --> reviewed: Student confirms corrections
  reviewed --> analyzing: Required resources ready
  analyzing --> complete: All question reports validated
  analyzing --> failed: Retrieval or LLM failure
  failed --> processing: Retry OCR
  failed --> reviewed: Correct and confirm
  failed --> analyzing: Retry confirmed analysis
  complete --> complete: Cached analysis request
```

Startup marks interrupted processing/analyzing jobs as failed. Use a single API worker. Background task execution is not a durable distributed queue. A production worker queue would replace this mechanism.

## API map

Interactive OpenAPI documentation is generated from schemas at `/docs`; JSON schema at `/openapi.json`.

| Method and path | Access | Purpose |
| --- | --- | --- |
| GET /api/health | Public | MongoDB / Ollama / model readiness |
| POST /api/auth/register | Public | Student or invited teacher account |
| POST /api/auth/login | Public | Cookie session |
| GET /api/auth/me | Signed in | Current public profile |
| POST /api/auth/logout | Signed in | Revoke session |
| POST /api/auth/forgot | Public | Generic reset response through configured SMTP |
| POST /api/auth/reset | Token holder | Single-use reset and revoke all sessions |
| GET /api/tests | Signed in | Teacher-owned / student-cohort tests |
| POST /api/tests | Teacher | Create test |
| PUT /api/tests/{id} | Owning teacher | Edit before submissions |
| GET /api/tests/{id}/resources | Authorized cohort | Resource metadata |
| POST /api/tests/{id}/resources | Owning teacher | Multipart `kind`, `file` upload |
| POST /api/tests/{id}/draft-questions | Owning teacher | Unsaved AI draft for teacher review |
| GET /api/resources/{id}/file | Authorized cohort | Resource download |
| POST /api/resources/{id}/retry | Owning teacher | Reprocess resource |
| DELETE /api/resources/{id} | Owning teacher | Delete file and vectors |
| POST /api/tests/{id}/submissions | Matching student | Multipart evaluated PDF upload |
| GET /api/submissions | Student | Own evaluation history |
| GET /api/submissions/{id} | Owner student | OCR / answers / report |
| GET /api/submissions/{id}/file | Owner student | Original sheet |
| PUT /api/submissions/{id}/review | Owner student | Validated corrections and confirmation |
| POST /api/submissions/{id}/retry-ocr | Owner student | Retry unconfirmed/failed OCR |
| POST /api/submissions/{id}/analyze | Owner student | Claim analysis job / return cached result |
| GET, POST /api/submissions/{id}/chat | Owner student | Private grounded conversation |
| GET, POST /api/chat | Student | Dashboard assistant over own completed reports |
| GET /api/dashboard | Signed in | Role-specific insights |

Invalid input uses 422; denied role/cohort uses 403; another student's submission uses 404; duplicate registration / concurrent processing / locked edits use 409. Model or database outages use actionable errors. Work scheduled as background processing returns 202. The client polls status rather than maintaining a long upload request.

## Statistical interpretation

Teacher scores use one submission per student and test, available as soon as the booklet is read. Percentages are normalized by the maximum for the questions included in that submission. Unknown marks exclude that score from percentage averages. Categories compare a student with the average of the same test: within 5 percentage points is Average, above that Above Average, below that Below Average. Unverified totals are excluded. These are descriptive bands, not a learned classifier. Teachers receive no topic or feedback data. Student weak-topic counts use teacher-defined labels, require an actual reported error/omission, and count each topic at most once per test. A repeated student topic therefore indicates recurrence across distinct tests. Future-score prediction stays unavailable without a validated dataset/model.

## Model behavior and privacy boundaries

Teacher-provided source content and student answers are explicitly treated as untrusted data in prompts. Structured output is validated before saving. Correct/incorrect findings must include verbatim student and reference quotations, with a valid application-assigned source identifier. The backend checks quote containment and refuses unverified output. This establishes traceability but does not prove semantic correctness. Hallucinations, omissions and OCR errors remain possible. Model-generated marks are never accepted. Source references are assembled by the application, not generated by the LLM. Chat receives only the current student's chosen evaluation and the assigned test's sources; an exact question label focuses long-report context.

No external AI service receives student content. The UI currently loads optional Google Fonts; remove the first CSS import for a fully offline interface (system fallbacks work). MongoDB and file storage must be backed up together. Keep `.env`, storage and runtime models out of Git.
