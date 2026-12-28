import math

import pytest as pt

import assesspy as ap
from assesspy.metrics import _calculate_vei


class TestCI:
    @pt.fixture(params=["cod", "prd", "prb", "vei"])
    def metric(self, request):
        return request.param

    @pt.fixture(params=[0.50, 0.20, 0.10, 0.05])
    def alpha(self, request):
        return request.param

    def test_metric_ci_output_with_alpha(self, metric, alpha, ccao_data):
        expected = {
            "cod": {
                0.50: (17.30233, 18.27170),
                0.20: (16.83710, 18.79953),
                0.10: (16.61336, 18.97916),
                0.05: (16.49595, 19.19573),
            },
            "prd": {
                0.50: (1.043290, 1.053368),
                0.20: (1.038444, 1.058439),
                0.10: (1.036563, 1.061334),
                0.05: (1.034447, 1.062625),
            },
            "prb": {
                0.50: (-0.00320422, 0.00815580),
                0.20: (-0.00831969, 0.01327127),
                0.10: (-0.01138384, 0.01633542),
                0.05: (-0.01404379, 0.01899536),
            },
            "vei": {
                0.50: (-6.133154, 0.157301),
                0.20: (-8.963751, 2.987897),
                0.10: (-10.657814, 4.681960),
                0.05: (-12.127188, 6.151334),
            },
        }
        ci_l, ci_u = getattr(ap, f"{metric}_ci")(
            *ccao_data, nboot=500, alpha=alpha
        )
        assert pt.approx(ci_l, rel=0.01) == expected[metric][alpha][0]
        assert pt.approx(ci_u, rel=0.01) == expected[metric][alpha][1]

    def test_metric_ci_raises_on_bad_input(self, metric, bad_input):
        with pt.raises(Exception):
            getattr(ap, f"{metric}_ci")(*bad_input, nboot=200)

    def test_metric_ci_succeeds_on_good_input(self, metric, good_input):
        result = getattr(ap, f"{metric}_ci")(*good_input, nboot=200)
        assert isinstance(result, tuple)
        assert not any(math.isnan(x) for x in result)

    @pt.mark.parametrize("metric", ["cod", "prd"])
    @pt.mark.parametrize("nboot", [0, -10])
    def test_metric_ci_raises_on_bad_nboot(self, metric, ccao_data, nboot):
        with pt.raises(Exception):
            getattr(ap, f"{metric}_ci")(*ccao_data, nboot=nboot)

    def test_vei_ci_matches_iaao_example(self, iaao_vei_data):
        # Table E.6.2
        ci_l, ci_u = ap.vei_ci(*iaao_vei_data)
        assert (round(ci_l, 2), round(ci_u, 2)) == (29.52, 67.54)
        _, _, groups = _calculate_vei(*iaao_vei_data)
        assert groups["se"].iloc[[0, -1]].round(5).tolist() == [
            0.07224,
            0.06957,
        ]

    def test_vei_ci_defaults_to_90_percent(self, ccao_data):
        assert ap.vei_ci(*ccao_data) == ap.vei_ci(*ccao_data, alpha=0.10)

    @pt.mark.parametrize("alpha", [0, 1, 1.5, -0.1])
    def test_vei_ci_raises_on_bad_alpha(self, ccao_data, alpha):
        with pt.raises(ValueError):
            ap.vei_ci(*ccao_data, alpha=alpha)

    def test_vei_ci_warns_on_small_sample(self, ccao_data):
        estimate, sale_price = ccao_data
        with pt.warns(UserWarning, match="at least 20 observations"):
            result = ap.vei_ci(estimate[:19], sale_price[:19])
        assert all(math.isnan(x) for x in result)
