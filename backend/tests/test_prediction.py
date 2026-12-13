import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pytest
from app.prediction import FEATURES, features, forecast


def training_module():
    path = Path(__file__).resolve().parents[2] / 'scripts' / 'train-prediction.py'
    spec = importlib.util.spec_from_file_location('train_prediction', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_history_features_do_not_need_a_future_score():
    assert features([50, 70]).tolist() == [70, 60, 10, 20, 2]
    with pytest.raises(ValueError):
        features([50])


def test_forecast_stays_unavailable_without_a_validated_model(tmp_path):
    path = tmp_path / 'model.json'
    assert not forecast([], str(path))['available']
    path.write_text('{invalid', encoding='utf8')
    assert not forecast([], str(path))['available']
    path.write_text(json.dumps({'version':1, 'features':FEATURES, 'eligible':False}), encoding='utf8')
    assert not forecast([{'marks':5,'max_marks':10}], str(path))['available']


def test_training_refuses_inadequate_real_history(tmp_path):
    csv_path = tmp_path / 'history.csv'
    csv_path.write_text('student_id,test_id,completed_at,marks,max_marks\ns1,t1,2025-01-01,5,10\n', encoding='utf8')
    artifact = tmp_path / 'model.json'
    with pytest.raises(ValueError, match='25 students'):
        training_module().train(csv_path, artifact)
    assert not artifact.exists()


def test_training_and_loading_contract_on_explicit_synthetic_unit_fixture(tmp_path):
    # This artificial regression fixture validates code only. It never creates an app model.
    lines = ['student_id,test_id,completed_at,marks,max_marks']
    for student in range(50):
        for test in range(12):
            stamp = datetime(2020,1,1,tzinfo=timezone.utc) + timedelta(days=test*30,minutes=student)
            lines.append(f's{student},t{test},{stamp.isoformat()},{95-4*test-student%6},100')
    csv_path = tmp_path / 'synthetic-unit-test.csv'
    csv_path.write_text('\n'.join(lines), encoding='utf8')
    artifact = tmp_path / 'temporary-model.json'
    model = training_module().train(csv_path, artifact)
    assert model['validation']['test_students'] >= 5
    assert model['validation']['mae'] < model['validation']['baseline_mae']
    assert model['eligible']
    result = forecast([{'marks':80,'max_marks':100},{'marks':76,'max_marks':100}],str(artifact))
    assert result['available'] and 0 <= result['estimated_percentage'] <= 100
    assert not forecast([{'marks':80,'max_marks':100}],str(artifact))['available']
