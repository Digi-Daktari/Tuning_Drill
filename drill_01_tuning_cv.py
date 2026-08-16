"""
================================================================================
DRILL 01: HONEST HYPERPARAMETER TUNING WITH CROSS-VALIDATION
The Darko Method 2026 | Module 10
================================================================================
Tune a model using cross-validation on the TRAINING data only; the test set stays
locked away for one final honest check. This is how you tune without fooling
yourself. Reads the real `employees` table.

RUN from the repository root:
  python curriculum/module-10-advanced-ml-and-production/drills/drill_01_tuning_cv.py
================================================================================
"""

import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents))

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, cross_val_score, RandomizedSearchCV
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

from darko_data import db


def prepare():
    df = db.read_source("employees").dropna(subset=["salary"]).reset_index(drop=True)
    years = pd.to_numeric(df["years_experience"].replace(99, np.nan), errors="coerce")
    df["years_experience"] = years.fillna(years.median())
    for col in ["department", "city"]:
        df[col] = df[col].fillna("Unknown")
    X = pd.get_dummies(df[["years_experience", "department", "city"]],
                       columns=["department", "city"], drop_first=True)
    return train_test_split(X, df["salary"], test_size=0.2, random_state=42)


def main() -> None:
    X_train, X_test, y_train, y_test = prepare()

    # STEP 1: cross-validate a default model on the TRAINING data only. 5-fold CV
    # trains five times, each validating on a different fifth of the training set.
    base = RandomForestRegressor(n_estimators=100, random_state=42)
    cv_scores = cross_val_score(base, X_train, y_train, cv=5, scoring="neg_mean_absolute_error")
    print("=== Cross-validation on TRAINING data (test set untouched) ===")
    print(f"Default model CV MAE: ${-cv_scores.mean():,.0f} (+/- ${cv_scores.std():,.0f} across folds)")

    # STEP 2: search hyperparameters, each candidate scored by cross-validation.
    param_space = {
        "n_estimators": [50, 100, 200, 400],
        "max_depth": [None, 5, 10, 20],
        "min_samples_split": [2, 5, 10],
    }
    search = RandomizedSearchCV(RandomForestRegressor(random_state=42), param_space,
                                n_iter=10, cv=5, scoring="neg_mean_absolute_error", random_state=42)
    search.fit(X_train, y_train)        # only training data goes in
    print(f"\nBest hyperparameters found: {search.best_params_}")
    print(f"Best CV MAE: ${-search.best_score_:,.0f}")

    # STEP 3: only now, once, touch the test set for the final honest measure.
    best = search.best_estimator_
    test_mae = mean_absolute_error(y_test, best.predict(X_test))
    print("\n=== Final honest check on the held-out test set (used once) ===")
    print(f"Tuned model test MAE: ${test_mae:,.0f}")

    print("\nDrill 01 complete. We tuned entirely with cross-validation on the TRAINING")
    print("data; the test set was touched once, at the very end. That discipline is the")
    print("difference between honest tuning and self-deception.")


if __name__ == "__main__":
    main()
