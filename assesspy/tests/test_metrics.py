import math

import pytest as pt

import assesspy as ap


class TestMetrics:
    @pt.fixture(params=["cod", "prd", "prb", "mki", "ki"])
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
        }
        assert pt.approx(metric_val, rel=0.01) == expected[metric]

    def test_metric_value_is_correct_iaao(
        self, metric, iaao_data_name, iaao_data
    ):
        if metric in ["mki", "ki"]:
            return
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

    @pt.mark.parametrize(
        "ratio, expected",
        [(0.9, False), (0.91, True), (1.0, True), (1.1, True), (1.11, False)],
    )
    def test_med_ratio_met_boundaries(self, ratio, expected):
        assert ap.med_ratio_met(ratio) == expected

    def test_metric_has_numeric_output(self, metric_val):
        assert type(metric_val) is float

    def test_metric_raises_on_bad_input(self, metric, bad_input):
        with pt.raises(ValueError):
            getattr(ap, metric)(*bad_input)

    def test_metric_succeeds_on_good_input(self, metric, good_input):
        result = getattr(ap, metric)(*good_input)
        assert type(result) is float
        assert not math.isnan(result)

    def test_metric_met_function_thresholds(self, metric, metric_val):
        if metric == "ki":
            return
        expected = {
            "cod": False,
            "prd": False,
            "prb": True,
            "mki": False,
        }
        assert getattr(ap, f"{metric}_met")(metric_val) == expected[metric]
