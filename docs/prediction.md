# Optional performance prediction

No predictive model is bundled or enabled from invented student records. Without a qualifying model artifact and at least two readable historical scores, the student dashboard reports that prediction is unavailable.

The implementation includes a reproducible training command for a real, consented historical dataset:

```powershell
.\.venv\Scripts\python.exe scripts\train-prediction.py D:\your-private-data\history.csv
```

CSV columns:

```csv
student_id,test_id,completed_at,marks,max_marks
```

Use opaque student identifiers, unique student/test pairs, ISO timestamps, teacher-awarded marks and positive maximum marks. Each student's observations must be chronological, with distinct timestamps. The target is the percentage in the **next completed test**, not the teacher's grade for an already evaluated sheet. Do not mix incompatible courses, mark definitions or nonchronological old-sheet uploads. Keep private CSV files outside the repository or under a gitignored directory.

## Features and algorithm

Only earlier scores are used for each training example. Features are the latest percentage, mean and standard deviation over up to three recent percentages, recent change per test, and number of observed tests. At least two earlier observations are needed. Contextual strengths, weaknesses and learning suggestions are produced separately by the RAG feedback pipeline.

The model is standardized ridge regression with fixed regularization alpha=10. Means/scales are fitted only on training examples; the intercept is the training target mean. The artifact stores plain JSON coefficients and metadata, not an executable pickle. Predictions are constrained to 0–100 and never replace teacher-awarded marks.

## Leakage prevention and release gate

Using seed 42, 20% of eligible student identities (at least five) are reserved for evaluation. A temporal cutoff is selected from the other students' target dates. Training examples are exclusively from training students on/before that cutoff; evaluation examples are exclusively from reserved students after it. A held-out student's earlier scores may be input features for that student's future score, but their examples are never used to fit the model.

The training command refuses insufficient data: at least 25 students with three or more observations, at least 100 resulting training examples, and at least 20 later evaluation examples from five held-out students are required. These are engineering minimums, not proof that a dataset is representative.

Evaluation reports MAE and RMSE against actual held-out percentages. The baseline repeats each student's latest observed percentage. The artifact becomes eligible only when its MAE beats that baseline. The app additionally checks the model format, feature names, sample-count gate, coefficients and metrics. A failed gate leaves prediction unavailable.

The default output is `backend/storage/performance-model.json`, selected by `PREDICTION_MODEL_PATH` in `.env`. The file includes the dataset SHA-256 fingerprint, algorithm/version, split cutoff, seed, training sample count, evaluation sample/student counts and metrics. It contains no raw student records. Review representativeness, subgroup errors and new-cohort drift before adopting it for real use. Do not tune repeatedly against the same final holdout and then report those errors as unbiased validation.

## Student presentation

An enabled forecast is labeled **Experimental estimate for the next completed test**. The dashboard displays historical validation MAE separately; MAE is not a confidence interval or a guarantee. With no historical dataset supplied for this project, no real model training result or forecast accuracy is claimed.

Unit tests include an explicitly artificial, temporary regression fixture to exercise training/loading code. Its model is written only inside a pytest temporary directory and is never installed into the application.
