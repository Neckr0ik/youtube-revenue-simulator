from dataclasses import replace
from datetime import date

import pytest

from main import MY_CHANNEL
from src.models import (DEFAULT_CPM, NICHE_CPMS, YOUTUBE_REVENUE_SHARE, YPP_WATCH_HOUR_RULES, ChannelConfig,
                        add_months, compare_niches, monetization_milestone, simulate, ypp_min_watch_hours)


def test_rpm_formula():
    cfg = ChannelConfig(name="x", niche="Gaming")
    assert cfg.rpm == pytest.approx(NICHE_CPMS["Gaming"] * YOUTUBE_REVENUE_SHARE)
    assert replace(cfg, monetized_view_share=0.5).rpm == pytest.approx(cfg.rpm / 2)


def test_unknown_niche_warns_and_uses_default_cpm():
    with pytest.warns(UserWarning, match="unknown niche 'Gamng'"):
        cfg = ChannelConfig(name="x", niche="Gamng")
    assert cfg.cpm == DEFAULT_CPM == 8.0


def test_known_niches_do_not_warn(recwarn):
    compare_niches(list(NICHE_CPMS), replace(MY_CHANNEL, months=2))
    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_no_revenue_before_monetization():
    df = simulate(MY_CHANNEL)
    pre = df[~df["is_monetized"]]
    assert not pre.empty and (pre["ad_revenue"] == 0).all() and (pre["sponsorship_revenue"] == 0).all()


def test_ypp_uses_trailing_12_month_watch_hours():
    df = simulate(MY_CHANNEL)
    first = df[df["is_monetized"]].iloc[0]
    assert first["subscribers"] >= 1_000 and first["watch_hours_12m"] >= first["ypp_required_hours"]
    # rolling window equals the sum of the last 12 monthly watch-hour values
    monthly = df["watch_hours_total"].diff().fillna(df["watch_hours_total"])
    assert df["watch_hours_12m"].iloc[-1] == pytest.approx(monthly.tail(12).sum(), rel=1e-3)


@pytest.mark.parametrize("day,hours", [
    (date(2020, 1, 1), 4_000), (date(2026, 12, 1), 4_000), (date(2027, 1, 31), 4_000),
    (date(2027, 2, 1), 8_000), (date(2030, 6, 1), 8_000),
])
def test_ypp_watch_hour_rule_changes_on_1_feb_2027(day, hours):
    assert ypp_min_watch_hours(day) == hours


@pytest.mark.parametrize("start,months,text", [
    (date(2026, 12, 1), 36, "4,000 h, then 8,000 h from 2027-02"),
    (date(2026, 12, 1), 2, "4,000 h"),            # run ends 2027-01, before the change
    (date(2027, 2, 1), 12, "8,000 h"),
    (date(2025, 1, 1), 36, "4,000 h, then 8,000 h from 2027-02"),
])
def test_ypp_rule_summary(start, months, text):
    from src.models import ypp_rule_summary
    assert ypp_rule_summary(start, months) == text


def test_ypp_rules_table_is_sorted_by_date():
    dates = [d for d, _ in YPP_WATCH_HOUR_RULES]
    assert dates == sorted(dates) and len(set(dates)) == len(dates)


def test_add_months_crosses_years():
    assert add_months(date(2026, 12, 1), 0) == date(2026, 12, 1)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 1)
    assert add_months(date(2026, 12, 1), 14) == date(2028, 2, 1)


def test_required_hours_column_switches_at_the_rule_date():
    df = simulate(MY_CHANNEL).set_index("date")      # default start 2026-12
    assert df.loc["2026-12", "ypp_required_hours"] == df.loc["2027-01", "ypp_required_hours"] == 4_000
    assert df.loc["2027-02", "ypp_required_hours"] == df["ypp_required_hours"].iloc[-1] == 8_000


def test_old_rule_reproduces_previous_scenario():
    # Starting in 2025-01 the channel is accepted in month 20 (2026-08), before the rule change at month 26,
    # so the 8,000 h threshold never applies to it: channels already in YPP are not affected.
    old = simulate(replace(MY_CHANNEL, start_date=date(2025, 1, 1)))
    ms = monetization_milestone(old)
    assert (old.loc[old["month"] <= 25, "ypp_required_hours"] == 4_000).all()
    assert (old.loc[old["month"] >= 26, "ypp_required_hours"] == 8_000).all()
    assert ms["monetization_month"] == 20 and ms["total_revenue"] == pytest.approx(29_727.28, abs=0.01)


def test_new_rule_delays_monetization_for_the_same_channel():
    old = monetization_milestone(simulate(replace(MY_CHANNEL, start_date=date(2025, 1, 1))))
    new = monetization_milestone(simulate(MY_CHANNEL))
    assert new["monetization_month"] > old["monetization_month"]
    assert new["total_revenue"] < old["total_revenue"]


def test_never_monetizes_when_too_small():
    cfg = ChannelConfig(name="tiny", niche="Gaming", initial_subscribers=50, monthly_sub_growth_rate=0.0)
    df = simulate(cfg)
    assert not df["is_monetized"].any() and df["total_revenue"].sum() == 0
    assert monetization_milestone(df)["monetization_month"] is None


def test_cumulative_revenue_consistent():
    df = simulate(MY_CHANNEL)
    parts = df["ad_revenue"] + df["sponsorship_revenue"] + df["membership_revenue"]
    assert (abs(parts - df["total_revenue"]) < 0.02).all()
    assert df["cumulative_revenue"].iloc[-1] == pytest.approx(df["total_revenue"].sum(), abs=0.5)


def test_months_parameter():
    df = simulate(replace(MY_CHANNEL, months=12))
    assert len(df) == 12 and monetization_milestone(df)["months"] == 12


def test_niche_comparison_keeps_all_channel_settings():
    # Regression: comparison used to drop sponsorship/membership settings, so the
    # channel's own niche showed a different total than simulate() did.
    own = monetization_milestone(simulate(MY_CHANNEL))
    comp = compare_niches(list(NICHE_CPMS), MY_CHANNEL).set_index("niche")
    assert comp.loc[MY_CHANNEL.niche, "total_revenue_usd"] == pytest.approx(own["total_revenue"], abs=0.01)
    assert comp.loc[MY_CHANNEL.niche, "ad_revenue_usd"] == pytest.approx(own["total_ad_revenue"], abs=0.01)


def test_ad_revenue_scales_with_cpm_only():
    comp = compare_niches(["Finance & Business", "Gaming"], MY_CHANNEL).set_index("niche")
    ratio = comp.loc["Finance & Business", "ad_revenue_usd"] / comp.loc["Gaming", "ad_revenue_usd"]
    assert ratio == pytest.approx(NICHE_CPMS["Finance & Business"] / NICHE_CPMS["Gaming"], rel=1e-3)
    # same growth settings -> same subscribers in every niche
    assert comp["final_subscribers"].nunique() == 1


def test_watch_hours_use_view_retention():
    cfg = replace(MY_CHANNEL, months=3)
    full = simulate(replace(cfg, avg_view_retention=1.0))
    part = simulate(replace(cfg, avg_view_retention=0.4))
    assert (part["monthly_views"] == full["monthly_views"]).all()
    row = part.iloc[0]
    assert row["watch_hours_month"] == pytest.approx(
        row["monthly_views"] * cfg.avg_video_length_min * 0.4 / 60, abs=0.1)
    assert part["watch_hours_12m"].iloc[-1] == pytest.approx(full["watch_hours_12m"].iloc[-1] * 0.4, rel=1e-3)


def test_default_retention_is_documented_value():
    from src.models import DEFAULT_VIEW_RETENTION
    assert ChannelConfig(name="x", niche="Gaming").avg_view_retention == DEFAULT_VIEW_RETENTION == 0.40


def test_lower_retention_delays_monetization():
    early = monetization_milestone(simulate(replace(MY_CHANNEL, avg_view_retention=1.0)))["monetization_month"]
    late = monetization_milestone(simulate(MY_CHANNEL))["monetization_month"]
    assert early < late


@pytest.mark.parametrize("videos,deals", [(1, 1), (3, 1), (4, 1), (7, 1), (8, 2), (12, 3)])
def test_sponsorship_deals_rule(videos, deals):
    from src.models import sponsorship_deals
    assert sponsorship_deals(videos) == deals
    df = simulate(replace(MY_CHANNEL, videos_per_month=videos, months=36, avg_view_retention=1.0,
                          initial_subscribers=5_000))
    paid = df[df["sponsorship_revenue"] > 0]["sponsorship_revenue"]
    assert not paid.empty and (paid == MY_CHANNEL.sponsorship_fee_usd * deals).all()


def test_memberships_need_threshold_and_start_month():
    cfg = replace(MY_CHANNEL, initial_subscribers=40_000, monthly_sub_growth_rate=0.0, months=30)
    df = simulate(cfg)
    assert (df.loc[df["month"] < cfg.memberships_start_month, "membership_revenue"] == 0).all()
    expected = 40_000 * cfg.membership_rate * cfg.membership_price_usd
    assert df.loc[df["month"] >= cfg.memberships_start_month, "membership_revenue"].tolist() == \
        [pytest.approx(expected, abs=0.01)] * (cfg.months - cfg.memberships_start_month + 1)
    assert simulate(replace(cfg, initial_subscribers=29_000))["membership_revenue"].sum() == 0


def test_memberships_require_ypp():
    # Regression: with the subscriber threshold at 0, memberships used to pay before YPP acceptance.
    cfg = replace(MY_CHANNEL, memberships_min_subs=0, memberships_start_month=1)
    df = simulate(cfg)
    assert (df.loc[~df["is_monetized"], "membership_revenue"] == 0).all()
    assert (df.loc[df["is_monetized"], "membership_revenue"] > 0).all()
    assert not df["is_monetized"].all()          # the scenario really has pre-YPP months
