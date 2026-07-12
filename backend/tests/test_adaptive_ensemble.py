import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.models import ensemble


def test_adaptive_weights_ignore_inaccurate_wrapper_model():
    metrics = {
        "elo": {"log_loss_after": 0.9831, "n_samples": 380},
        "poisson": {"log_loss_after": 1.0154, "n_samples": 380},
        "dixon_coles": {"log_loss_after": 1.0082, "n_samples": 380},
        "feature_adjusted_ensemble": {"log_loss_after": 1.0369, "n_samples": 380},
    }

    weights = ensemble.adaptive_weights_from_log_loss(metrics)

    assert set(weights) == {"elo", "poisson", "dixon_coles"}
    assert "feature_adjusted_ensemble" not in weights
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    assert weights["elo"] > weights["dixon_coles"]
    assert weights["dixon_coles"] == 0.0
    assert weights["poisson"] == 0.0


def test_adaptive_weights_fallback_to_default_without_metric_evidence():
    weights = ensemble.adaptive_weights_from_log_loss({})

    assert weights == ensemble.DEFAULT_WEIGHTS


if __name__ == "__main__":
    test_adaptive_weights_ignore_inaccurate_wrapper_model()
    test_adaptive_weights_fallback_to_default_without_metric_evidence()
    print("adaptive ensemble tests passed")
