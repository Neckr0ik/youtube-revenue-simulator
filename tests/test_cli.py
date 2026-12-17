import main


def test_default_run_with_charts(tmp_path, capsys):
    assert main.main(["--out", str(tmp_path), "--csv"]) == 0
    assert f"Outputs saved to {tmp_path}/" in capsys.readouterr().out
    assert (tmp_path / "02_niche_comparison.png").exists()
    assert (tmp_path / "monthly_results.csv").exists()


def test_flags_override_config(tmp_path, capsys):
    assert main.main(["--niche", "Gaming", "--months", "12", "--no-charts", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Channel niche : Gaming" in out and "12-month total revenue" in out


import pytest


@pytest.mark.parametrize("args", [
    ["--monetized-share", "1.5"], ["--monetized-share", "-0.1"], ["--months", "0"],
    ["--retention", "0"], ["--retention", "1.2"], ["--videos", "0"], ["--subs", "-5"],
    ["--growth", "-1"], ["--length", "0"], ["--months", "abc"],
    ["--start", "2027-13"], ["--start", "2027"], ["--start", "1999-12"], ["--start", "2101-01"],
])
def test_out_of_range_flags_are_rejected(args, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        main.main(args + ["--no-charts", "--out", str(tmp_path)])
    assert e.value.code == 2
    assert "error:" in capsys.readouterr().err


def test_retention_flag(tmp_path, capsys):
    # --start 2025-01: the channel is accepted (month 11) long before the 2027-02 rule change applies
    assert main.main(["--retention", "1.0", "--start", "2025-01", "--no-charts", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "100% watched on average" in out and "YPP monetization       Month 11" in out


def test_start_flag_selects_ypp_rule(tmp_path, capsys):
    assert main.main(["--no-charts", "--out", str(tmp_path)]) == 0
    default = capsys.readouterr().out
    assert "Start month   : 2026-12  |  YPP watch hours (12 mo): 4,000 h, then 8,000 h from 2027-02" in default
    assert main.main(["--start", "2027-02", "--no-charts", "--out", str(tmp_path)]) == 0
    late = capsys.readouterr().out
    assert "YPP watch hours (12 mo): 8,000 h" in late and "then" not in late.split("[1/3]")[0]


def test_outputs_message_only_when_something_is_saved(tmp_path, capsys):
    main.main(["--no-charts", "--out", str(tmp_path)])
    assert "Outputs saved" not in capsys.readouterr().out
    main.main(["--no-charts", "--csv", "--out", str(tmp_path)])
    assert "Outputs saved" in capsys.readouterr().out
