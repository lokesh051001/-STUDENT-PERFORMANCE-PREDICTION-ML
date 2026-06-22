from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


class PreprocessingService:
    def __init__(self) -> None:
        self.numeric_features = ["attendance", "study_hours", "previous_score", "assignments"]
        self.categorical_features = ["name"]
        self.pipeline = self._build_pipeline()

    def _build_pipeline(self) -> ColumnTransformer:
        numeric_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )

        categorical_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]
        )

        return ColumnTransformer(
            transformers=[
                ("num", numeric_pipeline, self.numeric_features),
                ("cat", categorical_pipeline, self.categorical_features),
            ]
        )

    def fit_transform(self, data_frame: pd.DataFrame):
        return self.pipeline.fit_transform(data_frame)

    def transform(self, data_frame: pd.DataFrame):
        return self.pipeline.transform(data_frame)
