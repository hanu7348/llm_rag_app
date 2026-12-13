"""Train on user-supplied history; split by both student identity and time."""
import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.prediction import FEATURES, features


def train(dataset, destination):
    groups = defaultdict(list)
    seen = set()
    with Path(dataset).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        required = {'student_id', 'test_id', 'completed_at', 'marks', 'max_marks'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('CSV requires student_id,test_id,completed_at,marks,max_marks')
        for row in reader:
            student_id = row['student_id'].strip()
            key = (student_id, row['test_id'].strip())
            stamp = datetime.fromisoformat(row['completed_at'].replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            stamp = stamp.astimezone(timezone.utc)
            marks, maximum = float(row['marks']), float(row['max_marks'])
            if not all(np.isfinite(x) for x in (marks, maximum)) or not student_id or not key[1] or key in seen or maximum <= 0 or not 0 <= marks <= maximum:
                raise ValueError('Invalid or duplicate record: use unique student/test IDs and valid marks')
            seen.add(key)
            groups[student_id].append((stamp, marks / maximum * 100))
    examples = []
    for student_id, rows in groups.items():
        rows.sort()
        if len({stamp for stamp, _ in rows}) != len(rows):
            raise ValueError('Each student needs distinct chronological completion timestamps')
        for index in range(2, len(rows)):
            examples.append((student_id, rows[index][0], features([score for _, score in rows[:index]]), rows[index][1]))
    eligible_students = sorted({e[0] for e in examples})
    if len(eligible_students) < 25:
        raise ValueError('Need at least 25 students with three or more valid historical tests; no model was trained')
    rng = np.random.default_rng(42)
    rng.shuffle(eligible_students)
    held_out = set(eligible_students[:max(5, int(len(eligible_students) * .2))])
    training_dates = sorted({e[1] for e in examples if e[0] not in held_out})
    cutoff = training_dates[max(0, int(len(training_dates) * .7) - 1)]
    train_rows = [e for e in examples if e[0] not in held_out and e[1] <= cutoff]
    test_rows = [e for e in examples if e[0] in held_out and e[1] > cutoff]
    if len(train_rows) < 100 or len(test_rows) < 20 or len({e[0] for e in test_rows}) < 5:
        raise ValueError('Need at least 100 training samples and 20 later held-out samples from 5 unseen students; no model was trained')
    x = np.asarray([e[2] for e in train_rows]); y = np.asarray([e[3] for e in train_rows])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    standardized = (x - center) / scale
    intercept = float(y.mean())
    alpha = 10.0
    coefficients = np.linalg.solve(standardized.T @ standardized + alpha * np.eye(len(FEATURES)), standardized.T @ (y - intercept))
    test_x = np.asarray([e[2] for e in test_rows]); actual = np.asarray([e[3] for e in test_rows])
    predicted = np.clip((test_x - center) / scale @ coefficients + intercept, 0, 100)
    mae = float(np.abs(actual - predicted).mean())
    baseline_mae = float(np.abs(actual - test_x[:, 0]).mean())
    fingerprint = hashlib.sha256(Path(dataset).read_bytes()).hexdigest()
    model = {'version': 1, 'model_id': 'ridge-v1-' + fingerprint[:12], 'features': FEATURES,
             'algorithm': 'standardized ridge regression', 'alpha': alpha, 'seed': 42,
             'target': 'percentage in the next completed test', 'center': center.tolist(), 'scale': scale.tolist(),
             'coefficients': coefficients.tolist(), 'intercept': intercept,
             'dataset_sha256': fingerprint, 'created_at': datetime.now(timezone.utc).isoformat(),
             'time_cutoff': cutoff.isoformat(), 'train_samples': len(train_rows),
             'validation': {'mae': mae, 'rmse': float(np.sqrt(np.mean((actual-predicted)**2))),
                            'baseline_mae': baseline_mae, 'baseline': 'repeat the most recent score',
                            'test_samples': len(test_rows), 'test_students': len({e[0] for e in test_rows})},
             'eligible': mae < baseline_mae}
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(model, indent=2), encoding='utf8')
    temporary.replace(target)
    print(json.dumps({'model_path': str(target), 'eligible': model['eligible'], 'validation': model['validation']}, indent=2))
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', help='CSV of real historical teacher-awarded marks')
    parser.add_argument('--output', default=str(ROOT / 'backend' / 'storage' / 'performance-model.json'))
    args = parser.parse_args()
    try:
        train(args.dataset, args.output)
    except (ValueError, OSError) as exc:
        parser.exit(1, str(exc) + '\n')
