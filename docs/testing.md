# Validation record and acceptance plan

## Automated checks

- Backend suite: **62 tests passed**. Uses isolated mongomock databases and deterministic model substitutes; these prove application rules, not OCR or feedback quality. Coverage includes security, grounded-output rejection/correction, exact-quote attribution, distinct-test topic recurrence, forecast eligibility and training/loading behavior. Artificial regression data is confined to temporary unit-test files and is never installed as an app model.
- Production frontend build: passed.
- Playwright: teacher registration with invitation, test/question creation, student registration, cohort resource visibility, role-specific UI, session persistence after reload, logout and a 390 px mobile overflow check passed. No browser runtime errors were observed.
- Screenshot review: landing, teacher resources/dashboard, student dashboard and mobile dashboard inspected. The UI walkthrough is `ui-walkthrough.webm` (synthetic demo accounts, no real student records).
- Live local MongoDB + Ollama check: execution script `scripts/live-smoke.py`. When successful, writes `live-smoke-result.json` containing actual model outputs and exact fixture type. It runs document indexing, model-assisted question draft, two-page vision extraction, explicit review, per-answer RAG feedback, private chat and teacher aggregate checks. This is a typed fixture integration check, not handwritten accuracy evidence. An earlier run **passed** (2026-12-11, qwen2.5:7b / qwen2.5vl:3b / nomic-embed-text, about 365 s): OCR marks matched 5 and 4, the false random-order claim in 1(a) was flagged, the correct risk example in 1(b) was not, and teacher marks stayed 9/15. Known flaw from that run: 1(a) credits sequential phases but also lists "sequential progression" as missing. Human review is still required.

## Handwritten sheet check

One real 11-page evaluated sheet (2026-12-12, `qwen3.5:4b` for OCR and feedback, isolated test database): all 11 pages were read in about 97 s, all 9 questions were separated, and all 9 marks and the total of 39 matched the cover. Analysis finished in about 4 minutes against a placeholder question mapping and notes, not the real scheme. Known errors: one line of 3(a) was transcribed wrongly, a crossed-out diagram stayed in 2(c), and the feedback called a present point missing in 2(c) and criticised a drawn diagram in 3(a). One sheet does not establish accuracy; the acceptance plan below still applies.

The student's sheet is not stored in this repository.

## Automatic feedback check

Three typed booklets from `scripts/make-booklets.py` (2026-12-12, `qwen3.5:4b`, isolated database): the first-page totals 14, 9 and 4 out of 15 were read correctly, the teacher saw Above Average, Average and Below Average, and feedback finished 82 to 90 s after each upload with no student action. In the middle booklet the false random-order claim was reported as a conceptual mistake. Known errors: the report says "five phases" while listing six, and one deduction reason credits the student with mentioning costly changes, which the answer does not say. These are typed booklets, so this says nothing about handwriting accuracy.

## Backend coverage

| Scenario | Check |
| --- | --- |
| Registration validation | College email, USN prefix, matching passwords, duplicate email/USN |
| Teacher authorization | Invalid invitation rejected; student cannot create tests |
| Authentication | Wrong password, logout session revocation, reset expiry/single use |
| Request integrity | Cross-origin mutation rejected |
| Resource upload | Real PDF text extraction, embeddings stored, all required types |
| Invalid upload | Wrong extension, malformed PDF/DOCX |
| OCR mapping | Label spellings, lists inside answers, flagged continuation pages, unmapped labels |
| Cover marks | Rows must add up to the written total; impossible values stay blank |
| Unreadable page | Other pages are kept; the sheet fails only if no page is readable |
| Duplicate submission | Identical PDF bytes return existing result, no second processing job |
| Automatic flow | Feedback follows upload; a sheet waits for missing resources, then starts by itself |
| Categories | Compared with the class average of the same test; unverified totals excluded |
| Dashboard chat | Only the student's own reports; teacher and other students denied |
| Review | Marks cannot exceed maximum; question numbers must match scheme |
| Analysis | Teacher marks preserved; repeated requests return cached report |
| Missing marks | Unknown marks remain null, not zero |
| Privacy | Other student receives 404; teacher denied private report/chat |
| Cohorts | Students cannot access another branch's test/resources |
| Retrieval | FAISS source retrieval scoped to current test |
| Failure handling | Model failure stored as failed; explicit retry works |
| Scheme consistency | Teacher cannot change question map after submissions start |

## Required real-document acceptance

During live inspection the initial 3B text model incorrectly credited absent concepts and mislabeled valid risk mitigations. That report was rejected and removed from the demo database. The implementation was strengthened to require verifiable verbatim student/source quotations for correct/incorrect concept judgments, and the text model was upgraded to 7B. A second, bounded model pass audits omissions, demonstrated concepts and consistency across feedback fields. Mechanical quote errors are included in that pass. The final result must pass quote validation; otherwise analysis fails visibly. Quote validation and self-audit do not prove semantic correctness. Human review and the real-sheet validation below remain necessary.

The user must supply consented/appropriately anonymized evaluated answer sheets, actual question papers, schemes and approved reference books. None were included in the initial request. Do not claim these checks pass until they are run.

1. Use at least 10 representative sheets: clear and difficult handwriting, multiple pages, continuation answers, cross-outs, diagrams, tables, mathematical notation and unreadable teacher marks.
2. Produce human-verified transcriptions and question/mark mappings. Measure character/word error rate, exact question-label accuracy, exact readable-mark accuracy and rate of falsely confident text on unreadable spans.
3. Compare feedback to teacher judgments for correct concepts, wrong concepts, missing points and relevance. Include a long irrelevant answer and a concise correct answer. Record precision/recall for identified issues and qualitative usefulness.
4. Inspect all citations against the actual retrieved page excerpts. Record unsupported claims and references that do not substantiate the feedback.
5. Test two students and two teachers across separate cohorts. Try direct URLs and API identifiers; confirm private sheets, personalized feedback and chat remain inaccessible.
6. Restart the API and MongoDB; confirm saved resources, reports, chats and accounts remain. Interrupt OCR/analysis and verify explicit retry after restart.
7. Send a reset email through the user's configured SMTP account; confirm expiry, single use and revocation of old login sessions.
8. Record cold/warm latency and memory for typical PDFs. Adjust local model size to hardware. Record GPU/CPU and model version with results.

## Prediction gate

No application prediction model has been trained on invented students or random marks. The optional [training pipeline](prediction.md) implements ridge regression, a student/time-separated holdout, a last-score baseline and MAE/RMSE reporting. Training refuses insufficient history, and the app refuses artifacts that do not beat the baseline. A representative real dataset, provenance review and subgroup/drift checks are still needed before enabling a forecast. Until then, the UI correctly reports that reliable prediction is unavailable.

## Demonstration

The included UI video demonstrates account and resource flows. For a project presentation, open the live demo report and explain the distinction between a real model integration check on typed fixtures and accuracy testing on actual handwriting. A narrated final acceptance video should be recorded after real-sheet validation and SMTP configuration.
