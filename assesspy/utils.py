import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype


def check_inputs(*args, check_gt_zero: bool = True) -> None:
    out_msg = [""]
    for x in args:
        check = pd.Series(x)

        if check.isnull().any():
            out_msg.append("All input values cannot be null.")
        if len(check) <= 1:
            out_msg.append("All input values must have length greater than 1.")

        if is_numeric_dtype(check):
            if not all(np.isfinite(check) | check.isnull()):
                out_msg.append("All input values cannot be infinite.")
            if check_gt_zero and any(check <= 0):
                out_msg.append("All input values must be greater than 0.")
        else:
            out_msg.append("All input values must be numeric.")

    lengths = [len(pd.Series(x)) for x in args]
    if len(set(lengths)) > 1:
        out_msg.append("All input values must have the same length.")

    out_msg_set = set(out_msg)
    if len(out_msg_set) > 1:
        raise ValueError("\n".join(out_msg_set))
