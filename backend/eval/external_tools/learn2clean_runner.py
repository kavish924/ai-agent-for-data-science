"""Runs Learn2Clean on one table (Spec 10 NFR-28). Started by eval/external.py with the tool's own Python.

    python -I learn2clean_runner.py --probe     # version and commit of the tool as JSON
    python -I learn2clean_runner.py WORK_DIR    # job.json + in.csv + target.csv -> out.csv + info.json

out.csv: first column = number of the input row each output row comes from, then the tool's columns.

The script follows the tool's own experiments/tutorials/09_sequential_sb3_ppo.py: SequentialCleaningEnv,
DataStatsObserver, PPO with that tutorial's settings, 5,000 training steps, then one greedy episode.
Weights & Biases, Hydra and the progress bar of the tutorial are left out.
"""

import hashlib
import json
import logging
import platform
import sys
import warnings
from collections import OrderedDict
from importlib.metadata import distribution, version
from pathlib import Path

import numpy as np
import pandas as pd
from learn2clean import actions as l2c
from learn2clean.envs.sequential_cleaning_env import SequentialCleaningEnv
from learn2clean.observers.data_stats_observer import DataStatsObserver
from learn2clean.rewards.base_reward import BaseReward
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

# experiments/configs/actions/{deduplication,imputation,outlier_detection,feature_selection}.yaml,
# each built with its class defaults
ACTIONS = ("ExactDeduplicator", "ApproximateDeduplicator", "JaccardSimilarityDeduplicator",
           "EMImputer", "KNNImputer", "MeanImputer", "MedianImputer", "MFImputer", "MICEImputer",
           "RandomImputer", "IQROutlierCleaner", "LocalOutlierFactorCleaner", "ZScoreOutlierCleaner",
           "ChiSquareSelector", "LinearCorrelationSelector", "MutualInformationSelector",
           "RandomForestSelector", "VarianceThresholdSelector")
# experiments/configs/agent/ppo_sequential.yaml with the overrides of tutorials/09_sequential_sb3_ppo.yaml
PPO_PARAMS = {"policy": "MultiInputPolicy", "learning_rate": 0.001, "n_steps": 64, "batch_size": 16,
              "gamma": 0.99, "gae_lambda": 0.95, "ent_coef": 0.05}
TIMESTEPS = 5000
FOLDS = 5
CACHE_BYTES = 1_000_000_000


class CrossValidationReward(BaseReward):
    """The tool's TitanicAccuracyReward for any table: same two tiers, same depth-3 tree on the numeric
    columns, but cross-validation instead of one split, and R2 (not below 0) for a numeric target."""

    def __init__(self, X: pd.DataFrame, y: pd.Series, problem: str) -> None:
        super().__init__(X, y)
        self.initial_rows = len(X)
        self.classification = problem == "classification"

    def reset(self) -> None:
        pass

    def _model_score(self, X: pd.DataFrame, y: pd.Series) -> float:
        numeric = X.select_dtypes(include="number")
        if numeric.empty:
            return 0.0
        if self.classification:
            model = DecisionTreeClassifier(max_depth=3, random_state=42)
            folds = StratifiedKFold(FOLDS, shuffle=True, random_state=42)
        else:
            model = DecisionTreeRegressor(max_depth=3, random_state=42)
            folds = KFold(FOLDS, shuffle=True, random_state=42)
        try:
            return max(0.0, float(cross_val_score(model, numeric, y, cv=folds).mean()))
        except Exception:  # as in the tool's own reward
            return 0.0

    def __call__(self, X: pd.DataFrame, y: pd.Series) -> float:
        if X is None or X.empty:
            return 0.0
        if X.isna().any().any():
            return (1.0 - X.isna().sum().sum() / X.size) * 0.2
        # the environment never drops the target of a deleted row, so match them by row number
        return 0.5 + self._model_score(X, y.loc[X.index]) * float(np.sqrt(len(X) / self.initial_rows))


class Remembered:
    """An action or reward that is not computed twice on the same data. Every action used here is
    deterministic, so this changes the time and nothing else."""

    store: OrderedDict = OrderedDict()
    size = 0

    @classmethod
    def get(cls, name: str, X: pd.DataFrame, compute):
        digest = hashlib.sha256(repr([(c, str(t)) for c, t in X.dtypes.items()]).encode())
        digest.update(pd.util.hash_pandas_object(X, index=True).to_numpy().tobytes())
        key = (name, digest.digest())
        if key not in cls.store:
            try:
                value = ("ok", compute())
            except Exception as exc:  # keep the text only: the exception itself would hold on to the data
                value = ("error", f"{type(exc).__name__}: {exc}")
            size = int(value[1].memory_usage(deep=True).sum()) if isinstance(value[1], pd.DataFrame) else 100
            cls.store[key] = (value, size)
            cls.size += size
            while cls.size > CACHE_BYTES and len(cls.store) > 1:
                cls.size -= cls.store.popitem(last=False)[1][1]
            state, result = value
        else:
            cls.store.move_to_end(key)
            state, result = cls.store[key][0]
        if state == "error":
            raise RuntimeError(result)
        return result.copy() if isinstance(result, pd.DataFrame) else result


class RememberedAction:
    def __init__(self, action) -> None:
        self.action, self.name = action, action.name
        self.y = pd.Series(dtype=object)

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "RememberedAction":
        self.y = y
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        return Remembered.get(self.name, X, lambda: self.action.fit(X, self.y).transform(X))


class RememberedReward(CrossValidationReward):
    def __call__(self, X: pd.DataFrame, y: pd.Series) -> float:
        if X is None or X.empty:
            return super().__call__(X, y)
        return Remembered.get("reward", X, lambda: super(RememberedReward, self).__call__(X, y))


def probe() -> dict:
    origin = json.loads(distribution("Learn2Clean").read_text("direct_url.json") or "{}")
    return {"tool": "Learn2Clean", "version": version("Learn2Clean"),
            "commit": origin.get("vcs_info", {}).get("commit_id"), "python": platform.python_version(),
            "packages": {p: version(p) for p in ("pandas", "numpy", "scikit-learn", "torch",
                                                 "stable-baselines3", "gymnasium", "recordlinkage",
                                                 "datasketch")}}


def main(work: Path) -> None:
    logging.disable(logging.CRITICAL)
    warnings.filterwarnings("ignore")
    job = json.loads((work / "job.json").read_text(encoding="utf-8"))
    X = pd.read_csv(work / "in.csv")
    y = pd.read_csv(work / "target.csv").iloc[:, 0]
    actions = [RememberedAction(getattr(l2c, name)()) for name in job.get("actions", ACTIONS)]
    env = SequentialCleaningEnv(X=X, y=y, actions=actions, observer=DataStatsObserver(),
                                reward_calculator=RememberedReward(X, y, job["problem"]))
    model = PPO(env=DummyVecEnv([lambda: Monitor(env)]), seed=job["seed"], verbose=0, device="cpu",
                **PPO_PARAMS)
    model.learn(total_timesteps=job.get("timesteps", TIMESTEPS))

    obs, _ = env.reset()
    first = env.last_score
    pipeline, done = [], False
    while not done:
        chosen = int(model.predict(obs, deterministic=True)[0])
        obs, _, terminated, truncated, info = env.step(chosen)
        pipeline.append({"action": env.actions[chosen].name, "result": str(info["msg"])[:200]})
        done = terminated or truncated
    out = env.current_X
    if not out.index.is_unique or not out.index.isin(X.index).all():
        raise RuntimeError("Learn2Clean returned rows that cannot be traced to input rows")
    row = out.index.to_numpy()
    out = out.copy()
    out.insert(0, "__row__", row, allow_duplicates=True)
    out.to_csv(work / "out.csv", index=False, encoding="utf-8")
    (work / "info.json").write_text(json.dumps({"pipeline": pipeline, "score_before": float(first),
                                                "score_after": float(env.last_score)}), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1] == "--probe":
        print(json.dumps(probe()))
    else:
        main(Path(sys.argv[1]))
