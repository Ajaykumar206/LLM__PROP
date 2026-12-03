from typing import Tuple
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit


def create_composition_disjoint_splits(
    df: pd.DataFrame,
    group_col: str = "reduced_formula",
    val_size: float = 0.125,
    test_size: float = 0.125,
    random_state: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Splits dataset into Train / Validation / Test with ZERO overlap in reduced chemical formula.
    Guarantees composition-disjoint evaluation so polymorphs of the same composition never leak across splits.
    """
    groups = df[group_col].astype(str).values
    holdout_frac = val_size + test_size

    gss1 = GroupShuffleSplit(n_splits=1, test_size=holdout_frac, random_state=random_state)
    train_idx, temp_idx = next(gss1.split(df, groups=groups))

    train_df = df.iloc[train_idx].reset_index(drop=True)
    temp_df = df.iloc[temp_idx].reset_index(drop=True)

    rel_test = test_size / holdout_frac
    gss2 = GroupShuffleSplit(n_splits=1, test_size=rel_test, random_state=random_state + 1)
    val_idx, test_idx = next(gss2.split(temp_df, groups=temp_df[group_col].astype(str).values))

    val_df = temp_df.iloc[val_idx].reset_index(drop=True)
    test_df = temp_df.iloc[test_idx].reset_index(drop=True)

    # Strict leakage assertions
    tr_g = set(train_df[group_col].astype(str))
    va_g = set(val_df[group_col].astype(str))
    te_g = set(test_df[group_col].astype(str))
    assert tr_g.isdisjoint(va_g), "Data leakage detected between train and val reduced formulas!"
    assert tr_g.isdisjoint(te_g), "Data leakage detected between train and test reduced formulas!"
    assert va_g.isdisjoint(te_g), "Data leakage detected between val and test reduced formulas!"

    return train_df, val_df, test_df

