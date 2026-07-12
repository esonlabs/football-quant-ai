"""特征工程模块。

第四阶段（Phase 4）引入的特征工程入口：
- rolling_features: 滚动窗口特征
- elo_decay: 时间衰减 ELO
- team_form: 球队近期状态序列
- feature_builder: 特征组合
- feature_explain: 特征中文解释

所有计算都只基于已落库的真实历史比赛数据，绝不伪造。
"""

from .rolling_features import (
    RollingWindow,
    VenueType,
    compute_rolling_features,
)
from .elo_decay import (
    DecayEloState,
    DecayEloConfig,
    build_decay_elo_state,
    predict_decay_elo,
)
from .team_form import (
    compute_team_form,
    TeamFormResult,
)
from .feature_builder import (
    build_matchup_features,
    MatchupFeatures,
    FeatureQuality,
)
from .feature_explain import (
    build_feature_explanation,
)

__all__ = [
    "RollingWindow",
    "VenueType",
    "compute_rolling_features",
    "DecayEloState",
    "DecayEloConfig",
    "build_decay_elo_state",
    "predict_decay_elo",
    "compute_team_form",
    "TeamFormResult",
    "build_matchup_features",
    "MatchupFeatures",
    "FeatureQuality",
    "build_feature_explanation",
]
