import math

import pytest as pt

import assesspy as ap
from assesspy.metrics import _calculate_vei, _calculate_vei_groups


class TestMetrics:
    @pt.fixture(params=["cod", "prd", "prb", "mki", "ki", "vei"])
    def metric(self, request):
        return request.param

    @pt.fixture
    def metric_val(self, metric, ccao_data, quintos_data):
        if metric in ["mki", "ki"]:
            return getattr(ap, metric)(*quintos_data)
        return getattr(ap, metric)(*ccao_data)

    def test_metric_value_is_correct_ccao(self, metric, metric_val):
        expected = {
            "cod": 17.81456901196891,
            "prd": 1.0484192615223522,
            "prb": 0.0024757,
            "mki": 0.794,
            "ki": -0.06,
            "vei": -2.987927,
        }
        assert pt.approx(metric_val, rel=0.01) == expected[metric]

    def test_metric_value_is_correct_iaao(
        self, metric, iaao_data_name, iaao_data
    ):
        if metric in ["mki", "ki", "vei"]:
            return None
        else:
            result = getattr(ap, metric)(*iaao_data)
            expected = {
                "1_1": {
                    "cod": 29.8,
                    "prd": 0.98,
                    "prb": 0.232,
                },
                "1_4": {
                    "cod": 14.5,
                    "prd": 0.98,
                    "prb": 0.135,
                },
                "d_1": {
                    "cod": 7.5,
                    "prd": 1.027,
                    "prb": -0.120,
                },
                "d_2": {
                    "cod": 7.8,
                    "prd": 1.056,
                    "prb": -0.011,
                },
            }
            assert (
                pt.approx(result, rel=0.02) == expected[iaao_data_name][metric]
            )

    @pt.mark.parametrize("metric", ["mki", "ki"])
    def test_mki_tiebreaks_consistent(
        self, metric, quintos_data_with_tiebreaks
    ):
        sale_price, estimate, estimate_alt_sort_1, estimate_alt_sort_2 = (
            quintos_data_with_tiebreaks
        )
        fn = getattr(ap, metric)

        ref_val = fn(estimate, sale_price)

        for idx, est in enumerate(
            (estimate_alt_sort_1, estimate_alt_sort_2), start=1
        ):
            val = fn(est, sale_price)
            assert val == ref_val, (
                f"{metric.upper()} differs between estimate[0] and estimate_alt_sort_{idx}: "
                f"{ref_val} vs {val}"
            )

    def test_metric_has_numeric_output(self, metric_val):
        assert type(metric_val) is float

    def test_metric_raises_on_bad_input(self, metric, bad_input):
        with pt.raises(Exception):
            getattr(ap, metric)(*bad_input)

    def test_metric_succeeds_on_good_input(self, metric, good_input):
        result = getattr(ap, metric)(*good_input)
        assert type(result) is float
        assert result != float("NaN")

    def test_metric_met_function_thresholds(self, metric, metric_val):
        if metric == "ki":
            return None
        expected = {
            "cod": False,
            "prd": False,
            "prb": True,
            "mki": False,
            "vei": True,
        }
        assert getattr(ap, f"{metric}_met")(metric_val) == expected[metric]


class TestVEI:
    def test_vei_matches_iaao_example(self, iaao_vei_data):
        # Table E.6.1, using R7 ranking
        vei, _, groups = _calculate_vei(*iaao_vei_data)
        assert groups["n"].tolist() == [14, 13, 13, 14]
        assert groups["median_ratio"].round(4).tolist() == [
            0.7280,
            0.8620,
            0.7537,
            1.1491,
        ]
        assert round(vei, 2) == 48.53
        assert ap.vei(*iaao_vei_data) == vei
        assert not ap.vei_met(vei)

    @pt.mark.parametrize(
        "n, group_n, expected",
        [
            # Table E.5.2 (R7)
            (54, 4, [14, 13, 13, 14]),
            # Evenly divisible samples
            (100, 4, [25] * 4),
            (1000, 10, [100] * 10),
        ],
    )
    def test_vei_groups_match_iaao_ranking(self, n, group_n, expected):
        groups = _calculate_vei_groups(n, group_n)
        assert groups == sorted(groups)
        assert [groups.count(i + 1) for i in range(group_n)] == expected

    @pt.mark.parametrize(
        "n, expected", [(20, 2), (50, 2), (51, 4), (500, 4), (501, 10)]
    )
    def test_vei_group_count_depends_on_sample_size(
        self, ccao_data, n, expected
    ):
        estimate, sale_price = ccao_data
        _, _, groups = _calculate_vei(estimate[:n], sale_price[:n])
        assert len(groups) == expected

    def test_vei_warns_on_small_sample(self, ccao_data):
        estimate, sale_price = ccao_data
        with pt.warns(UserWarning, match="at least 20 observations"):
            result = ap.vei(estimate[:19], sale_price[:19])
        assert math.isnan(result)

    @pt.mark.parametrize(
        "x, expected",
        [(-10.5, False), (-10, True), (0, True), (10, True), (10.5, False)],
    )
    def test_vei_met_thresholds(self, x, expected):
        assert ap.vei_met(x) is expected

    # IAAO Table E.7.1 outcomes
    @pt.mark.parametrize(
        "x, ci, expected",
        [
            (5, (-2, 12), True),
            (9.5, (8.5, 10.5), True),
            (10.5, (9.5, 11.5), True),
            (-22.90, (-35.89, -9.90), True),
            (-22.90, (-35.89, -10.5), False),
            (10.5, (10.2, 10.8), False),
            (48.53, (29.52, 67.54), False),
        ],
    )
    def test_vei_met_with_ci(self, x, ci, expected):
        assert ap.vei_met(x, ci) is expected

    def test_vei_met_raises_on_bad_ci(self):
        with pt.raises(ValueError):
            ap.vei_met(20, (15,))
