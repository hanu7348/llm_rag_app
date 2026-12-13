"""Optional, validated ridge-regression forecasts. No fabricated training data."""
import json
from pathlib import Path
import numpy as np

FEATURES = ['last_score', 'recent_mean', 'recent_std', 'recent_change', 'observed_tests']


def features(scores):
    if len(scores) < 2:
        raise ValueError('At least two earlier scores are required')
    recent = np.asarray(scores[-3:], dtype=float)
    return np.asarray([recent[-1], recent.mean(), recent.std(), (recent[-1] - recent[0]) / (len(recent)-1), len(scores)], dtype=float)


def forecast(rows, artifact_path):
    unavailable = {'available': False, 'reason': 'Reliable future-score prediction requires a validated historical dataset. Current reports show observed trends only.'}
    if not artifact_path or not Path(artifact_path).is_file():
        return unavailable
    try:
        model = json.loads(Path(artifact_path).read_text(encoding='utf8'))
        if model.get('version') != 1 or model.get('features') != FEATURES or model.get('eligible') is not True:
            return unavailable
        metrics = model['validation']
        if metrics['test_samples'] < 20 or metrics['test_students'] < 5 or not 0 <= metrics['mae'] < metrics['baseline_mae']:
            return unavailable
        values = [r['marks'] / r['max_marks'] * 100 for r in rows if r.get('marks') is not None and r.get('max_marks', 0) > 0]
        if len(values) < 2:
            return {'available': False, 'reason': 'At least two completed tests with readable teacher marks are needed for an estimate.'}
        center, scale, coef = (np.asarray(model[k], dtype=float) for k in ('center', 'scale', 'coefficients'))
        if any(v.shape != (len(FEATURES),) or not np.isfinite(v).all() for v in (center, scale, coef)) or np.any(scale <= 0):
            return unavailable
        estimate = float((features(values) - center) / scale @ coef + model['intercept'])
        if not np.isfinite(estimate):
            return unavailable
        return {'available': True, 'estimated_percentage': round(float(np.clip(estimate, 0, 100)), 1),
                'validation_mae': round(metrics['mae'], 1), 'history_tests': len(values), 'model_id': model['model_id'],
                'label': 'Experimental estimate for the next completed test',
                'note': 'An estimate, not an awarded mark or guarantee. Validation MAE is historical average error, not a confidence interval.'}
    except (OSError, ValueError, KeyError, TypeError):
        return unavailable
