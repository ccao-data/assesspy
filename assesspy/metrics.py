import math
import warnings
from statistics import NormalDist
from typing import Optional, Union

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .utils import check_inputs


def cod(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    """
    COD is the average absolute percent deviation from the median ratio.
    It is a measure of horizontal equity in assessment. Horizontal equity means
    properties with a similar fair market value should be similarly assessed.

    Lower COD indicates higher uniformity/horizontal equity in assessment.
    The IAAO sets uniformity standards that define generally accepted ranges
    for COD depending on property class. See `IAAO Standard on Ratio Studies`_
    Section 9.1, Table 1.3 for a full list of standard COD ranges.

    .. _IAAO Standard on Ratio Studies: https://www.iaao.org/wp-content/uploads/Standard_on_Ratio_Studies.pdf

    .. note::
        The IAAO recommends trimming outlier ratios before calculating COD,
        as it is extremely sensitive to large outliers. The typical method used is
        dropping values beyond 3 * IQR (inner-quartile range). See
        `IAAO Standard on Ratio Studies`_ Appendix B.1.

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the COD of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate COD:
        import assesspy as ap

        ap.cod(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """
    check_inputs(estimate, sale_price)
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)
    ratio: pd.Series = estimate / sale_price

    n: int = ratio.size
    median_ratio: float = ratio.median()
    ratio_minus_med: pd.Series = ratio - median_ratio
    abs_diff_sum: float = ratio_minus_med.abs().sum()
    cod = float(100 / median_ratio * (abs_diff_sum / n))

    return cod


def prd(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    """
    PRD is the mean ratio divided by the mean ratio weighted by sale
    price. It is a measure of vertical equity in assessment. Vertical equity
    means that properties at different levels of the income distribution
    should be similarly assessed.

    PRD centers slightly above 1 and has a generally accepted value of between
    0.98 and 1.03, as defined in the `IAAO Standard on Ratio Studies`_
    Section 9.2.7. Higher PRD values indicate regressivity in assessment.

    .. _IAAO Standard on Ratio Studies: https://www.iaao.org/wp-content/uploads/Standard_on_Ratio_Studies.pdf

    .. note::
       The IAAO recommends trimming outlier ratios before calculating PRD,
       as it is extremely sensitive to large outliers. PRD is being deprecated in
       favor of PRB and MKI, which are less sensitive to outliers and easier
       to interpret.

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the PRD of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate PRD:
        import assesspy as ap

        ap.prd(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """
    check_inputs(estimate, sale_price)
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)
    ratio: pd.Series = estimate / sale_price

    prd = float(ratio.mean() / (ratio * sale_price / sale_price.sum()).sum())

    return prd


def _calculate_prb(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> sm.regression.linear_model.RegressionResultsWrapper:
    """
    Helper function to calculate PRB, since the same code gets re-used for
    both prb() and prb_ci().
    """
    check_inputs(estimate, sale_price)
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)
    ratio: pd.Series = estimate / sale_price
    median_ratio: float = ratio.median()

    lhs: pd.Series = (ratio - median_ratio) / median_ratio
    rhs: pd.Series = ((estimate / median_ratio) + sale_price).apply(
        lambda x: math.log2(x / 2)
    )

    prb_model = sm.OLS(
        endog=lhs.to_numpy(), exog=sm.tools.tools.add_constant(rhs.to_numpy())
    ).fit(method="qr")

    return prb_model


def prb(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    r"""
    PRB is an index of vertical equity that quantifies the
    relationship between ratios and estimated values as a percentage. In
    concrete terms, a PRB of 0.02 indicates that, on average, ratios increase
    by 2\% whenever the estimated values increase by 100 percent.

    PRB is centered around 0 and has a generally accepted value of between
    -0.05 and 0.05, as defined in the `IAAO Standard on Ratio Studies`_
    Section 9.2.7. Higher PRB values indicate progressivity in assessment,
    while negative values indicate regressivity.

    .. _IAAO Standard on Ratio Studies: https://www.iaao.org/wp-content/uploads/Standard_on_Ratio_Studies.pdf

    .. note: PRB is significantly less sensitive to outliers than PRD or COD.

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the PRB of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate PRB:
        import assesspy as ap

        ap.prb(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """
    prb_model = _calculate_prb(estimate, sale_price)
    # Select index position 1, since 0 is the intercept term
    prb = float(prb_model.params[1])

    return prb


def _calculate_gini(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> tuple[float, float]:
    """
    Helper function to calculate the Gini coefficients of sales and estimated
    values. Note that the estimated value Gini is based on the sale price order.
    """
    check_inputs(estimate, sale_price)

    estimate = (
        pd.Series(estimate, dtype=float)
        .rename("estimate")
        .reset_index(drop=True)
    )
    sale_price = (
        pd.Series(sale_price, dtype=float)
        .rename("sale_price")
        .reset_index(drop=True)
    )
    df = pd.concat([estimate, sale_price], axis=1)
    # This Gini coefficient algorithm is sensitive to the order of the input
    # observations: If multiple observations share the same sale price but have
    # different estimates, the output coefficients will be different depending
    # on which of the sales with identical prices gets ordered first in the
    # input dataframe. To ensure a stable sort order, Quintos recommends
    # sorting by ascending sale price and then by descending estimate to break
    # any ties. This produces "worst case" MKI/KI statistics, but ensures those
    # statistics are deterministic. See this issue for more discussion:
    # https://github.com/ccao-data/assesspy/issues/33#issuecomment-3180632954
    df.sort_values(
        by=["sale_price", "estimate"],
        ascending=[True, False],
        kind="mergesort",
        inplace=True,
    )
    df.reset_index(drop=True, inplace=True)
    a_sorted, sp_sorted = df["estimate"], df["sale_price"]
    n: int = a_sorted.size

    assessed_sum: float = sum(a_sorted[i] * (i + 1) for i in range(n))
    g_assessed: float = 2 * assessed_sum / a_sorted.sum() - (n + 1)
    gini_assessed: float = g_assessed / float(n)

    sale_price_sum: float = sum(sp_sorted[i] * (i + 1) for i in range(n))
    g_sale_price: float = 2 * sale_price_sum / sp_sorted.sum() - (n + 1)
    gini_sale_price: float = g_sale_price / float(n)

    return gini_assessed, gini_sale_price


def mki(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    r"""
    The Modified Kakwani Index (MKI) is a Gini-based measure to test for
    vertical equity in assessment. It first orders properties by sale price
    (ascending), then calculates the Gini coefficient for sale values
    and estimated values (while remaining ordered by sale price). The
    Modified Kakwani Index is the ratio between the coefficients:
    $Gini of Estimated Values / Gini of Sale Prices$.

    For the Modified Kakwani Index:

    MKI < 1 is regressive
    MKI = 1 is vertical equity
    MKI > 1 is progressive

    .. Quintos, C. (2020). A Gini measure for vertical equity in property
        assessments. https://researchexchange.iaao.org/jptaa/vol17/iss2/2

    .. Quintos, C. (2021). A Gini decomposition of the sources of inequality in
        property assessments. https://researchexchange.iaao.org/jptaa/vol18/iss2/6

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the MKI of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate MKI:
        import assesspy as ap

        ap.mki(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """
    check_inputs(estimate, sale_price)
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)

    gini_assessed, gini_sale_price = _calculate_gini(estimate, sale_price)
    mki = float(gini_assessed / gini_sale_price)

    return mki


def ki(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    r"""
    The Kakwani Index (KI) is a Gini-based measure to test for
    vertical equity in assessment. It first orders properties by sale price
    (ascending), then calculates the Gini coefficient for sale values and
    estimated values (while remaining ordered by sale price). The Kakwani Index
    is the difference between the coefficients:
    $Gini of Estimated Values - Gini of Sale Prices$.

    For the Kakwani Index:

    KI < 0 is regressive
    KI = 0 is vertical equity
    KI > 0 is progressive

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the PRB of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate KI:
        import assesspy as ap

        ap.ki(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """

    check_inputs(estimate, sale_price)
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)

    gini_assessed, gini_sale_price = _calculate_gini(estimate, sale_price)
    ki = float(gini_assessed - gini_sale_price)

    return ki


def _calculate_vei_groups(n: int, group_n: int) -> list[int]:
    """
    Helper function to assign each observation (sorted by market value proxy)
    to a quantile group. Returns a list of group numbers, starting from 1.
    """
    pos = [i * (n - 1) // group_n + 1 for i in range(group_n + 1)]
    # The first group always starts from the first observation
    pos[0] = 0

    return [
        i for i in range(1, group_n + 1) for _ in range(pos[i] - pos[i - 1])
    ]


def _calculate_vei(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
    alpha: float = 0.10,
) -> tuple[float, tuple[float, float], Optional[pd.DataFrame]]:
    """
    Helper function to calculate VEI and its components, since the same code
    gets re-used for both vei() and vei_ci(). Returns the VEI point estimate,
    the VEI confidence interval, and per-quantile group statistics.
    """
    check_inputs(estimate, sale_price)
    if not 0 < alpha < 1:
        raise ValueError("'alpha' must be between 0 and 1.")
    estimate = pd.Series(estimate, dtype=float)
    sale_price = pd.Series(sale_price, dtype=float)
    ratio: pd.Series = estimate / sale_price
    median_ratio: float = ratio.median()
    n: int = ratio.size

    # VEI requires at least 2 groups of 10 sales
    if n < 20:
        warnings.warn("VEI requires at least 20 observations, returning NaN.")
        return float("nan"), (float("nan"), float("nan")), None

    # Market value proxy that gives equal weight to sale price and
    # median-adjusted estimated value. This is the same proxy used by PRB
    proxy: pd.Series = 0.5 * sale_price + 0.5 * (estimate / median_ratio)

    # Number of quantile groups depends on sample size
    if n >= 501:
        group_n = 10
    elif n >= 51:
        group_n = 4
    else:
        group_n = 2

    # Sort ratios by proxy and split into quantile groups. Use a stable sort so
    # that ties in the proxy keep their input order
    df = pd.DataFrame({"ratio": ratio, "proxy": proxy})
    df = df.sort_values(by="proxy", kind="mergesort").reset_index(drop=True)
    df["group"] = _calculate_vei_groups(n, group_n)
    df["log_ratio"] = np.log(df["ratio"])
    grouped = df.groupby("group")
    groups = pd.DataFrame(
        {"n": grouped.size(), "median_ratio": grouped["ratio"].median()}
    )

    # Standard error of the log median ratio for each group, converted back to
    # the raw scale by multiplying by the group median
    groups["se"] = (
        math.sqrt(math.pi / 2)
        * grouped["log_ratio"].std()
        / np.sqrt(groups["n"])
        * groups["median_ratio"]
    )
    first, last = groups.iloc[0], groups.iloc[-1]

    # VEI is the difference between the last and first quantile group medians
    # as a percentage of the overall sample median
    median_diff: float = last["median_ratio"] - first["median_ratio"]
    vei = float(100 * median_diff / median_ratio)

    # Combine the standard errors of the first and last groups, then construct
    # the VEI confidence interval
    se_diff: float = math.sqrt(first["se"] ** 2 + last["se"] ** 2)
    z: float = NormalDist().inv_cdf(1 - alpha / 2)
    ci = (
        float(100 * (median_diff - z * se_diff) / median_ratio),
        float(100 * (median_diff + z * se_diff) / median_ratio),
    )

    return vei, ci, groups


def vei(
    estimate: Union[list[int], list[float], pd.Series],
    sale_price: Union[list[int], list[float], pd.Series],
) -> float:
    r"""
    The Vertical Equity Indicator (VEI) is a measure of vertical equity. It
    compares the median ratio of the lowest-value properties to the median
    ratio of the highest-value properties.

    VEI is calculated as follows:

    1. Compute a ratio for each observation (estimate / sale price).
    2. Compute a market value proxy for each observation that gives equal
       weight to the sale price and the estimated value divided by the overall
       median ratio. This is the same proxy used by :func:`prb`.
    3. Sort observations by the proxy and split them into quantile groups:
       10 groups for 501+ observations, 4 groups for 51-500, and 2 groups
       for 20-50.
    4. Subtract the first quantile group's median ratio from the last quantile
       group's median ratio, divide by the overall median ratio, and multiply
       by 100.

    VEI is centered around 0 and has a generally accepted value of between
    -10 and 10. Negative values indicate regressivity in assessment, while
    positive values indicate progressivity.

    A VEI outside of the acceptable range should be tested for statistical
    significance using :func:`vei_ci`. The confidence interval is built from
    the standard errors of the log median ratios of the first and last quantile
    groups. If the confidence interval overlaps the -10 to 10 range, the VEI is
    still considered acceptable. See :func:`vei_met`.

    .. note::
        VEI requires at least 20 observations (10 per group). Smaller samples
        return ``NaN`` with a warning.

    :param estimate:
        A list or ``pd.Series`` of estimated values.
        Must be the same length as ``sale_price``.
    :param sale_price:
        A list or ``pd.Series`` of sale prices.
        Must be the same length as ``estimate``.
    :type estimate: Array-like numeric values
    :type sale_price: Array-like numeric values

    :return: A single float value containing the VEI of the inputs.
    :rtype: float

    :Example:

    .. code-block:: python

        # Calculate VEI:
        import assesspy as ap

        ap.vei(ap.ccao_sample().estimate, ap.ccao_sample().sale_price)
    """
    vei, _, _ = _calculate_vei(estimate, sale_price)

    return vei


# Functions to determine whether IAAO/Quintos fairness criteria is met


def med_ratio_met(x: float) -> bool:
    """
    Check whether median_ratio meets IAAO standards (between .9 and 1.1, inclusive).

    :param x: A single float value containing the median_ratio.
    :type x: float

    :return: A boolean value indicating whether the median_ratio meets IAAO standards.
    :rtype: bool
    """
    return 0.9 < x <= 1.1


def cod_met(x: float) -> bool:
    """
    Check whether COD meets IAAO standards (between 5 and 15, inclusive).

    :param x: A single float value containing the COD.
    :type x: float

    :return: A boolean value indicating whether the COD meets IAAO standards.
    :rtype: bool
    """
    return 5 < x <= 15


def prd_met(x: float) -> bool:
    """
    Check whether PRD meets IAAO standards (between 0.98 and 1.03, inclusive).

    :param x: A single float value containing the PRD.
    :type x: float

    :return: A boolean value indicating whether the PRD meets IAAO standards.
    :rtype: bool
    """
    return 0.98 < x <= 1.03


def prb_met(x: float) -> bool:
    """
    Check whether PRB meets IAAO standards (between -0.05 and 0.05, inclusive).

    :param x: A single float value containing the PRB.
    :type x: float

    :return: A boolean value indicating whether the PRB meets IAAO standards.
    :rtype: bool
    """
    return -0.05 < x <= 0.05


def mki_met(x: float) -> bool:
    """
    Check whether MKI meets the recommendations outlined by Quintos
    (between 0.95 and 1.05, inclusive).

    :param x: A single float value containing the MKI.
    :type x: float

    :return:
        A boolean value indicating whether the MKI meets
        Quintos' recommendations.
    :rtype: bool
    """
    return 0.95 < x <= 1.05


def vei_met(x: float, ci: Optional[tuple[float, float]] = None) -> bool:
    """
    Check whether VEI meets IAAO standards (between -10 and 10, inclusive).
    If ``ci`` is supplied, a VEI outside this range also meets the standard
    when its confidence interval overlaps the range.

    :param x: A single float value containing the VEI.
    :param ci:
        Optional. A tuple containing the lower and upper VEI confidence
        limits, as returned by :func:`vei_ci`.
    :type x: float
    :type ci: tuple[float, float]

    :return: A boolean value indicating whether the VEI meets IAAO standards.
    :rtype: bool
    """
    in_range = -10 <= x <= 10
    if ci is None:
        return in_range
    if len(ci) != 2:
        raise ValueError("'ci' must contain exactly two values.")

    # A VEI outside the acceptable range still passes if its confidence
    # interval overlaps the range
    return in_range or (ci[0] <= 10 and ci[1] >= -10)
