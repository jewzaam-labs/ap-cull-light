"""
Regression tests for the deep-review fixes in ap_cull_light.cull_lights.
"""

import json
import re
from unittest.mock import patch

import pytest

from ap_cull_light import cull_lights


def _meta(tmp_path, names, hfr=3.0):
    data = {}
    for name in names:
        path = tmp_path / "source" / "dir1" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data[str(path)] = {"filename": str(path), "type": "LIGHT", "hfr": hfr}
    return data


@patch("ap_common.get_filtered_metadata")
@patch("ap_cull_light.cull_lights.reject_image")
def test_non_numeric_hfr_warns_without_debug(mock_reject, mock_meta, tmp_path):
    data = _meta(tmp_path, ["a.fits"], hfr="bad")
    mock_meta.return_value = data
    with patch("ap_cull_light.cull_lights.logger") as mock_logger:
        cull_lights.cull_lights(
            source_dir=str(tmp_path / "source"),
            reject_dir=str(tmp_path / "reject"),
            max_hfr=2.5,
            debug=False,
        )
    assert "non-numeric HFR" in str(mock_logger.warning.call_args)


@patch("ap_common.get_filtered_metadata")
@patch("ap_cull_light.cull_lights.reject_image")
def test_missing_filename_not_counted_and_no_prompt(mock_reject, mock_meta, tmp_path):
    mock_meta.return_value = {"a.fits": {"type": "LIGHT", "hfr": 3.0}}
    with patch("builtins.input", side_effect=AssertionError("prompted")):
        with patch("ap_cull_light.cull_lights.logger") as mock_logger:
            cull_lights.cull_lights(
                source_dir=str(tmp_path / "source"),
                reject_dir=str(tmp_path / "reject"),
                max_hfr=2.5,
            )
    assert "missing 'filename'" in str(mock_logger.warning.call_args)
    mock_reject.assert_not_called()


@patch("ap_common.get_filtered_metadata")
@patch("ap_cull_light.cull_lights.reject_image")
def test_dir_short_relative_for_unnormalised_source_dir(
    mock_reject, mock_meta, tmp_path
):
    mock_meta.return_value = _meta(tmp_path, ["a.fits"])
    report_path = tmp_path / "report.json"
    odd_source = str(tmp_path / "source" / ".." / "source")
    cull_lights.cull_lights(
        source_dir=odd_source,
        reject_dir=str(tmp_path / "reject"),
        max_hfr=2.5,
        report_only_file=str(report_path),
    )
    report = json.loads(report_path.read_text())
    assert [e["directory"] for e in report] == ["dir1"]


@patch("ap_common.get_filtered_metadata")
def test_zero_light_frames_warns(mock_meta, tmp_path):
    mock_meta.return_value = {}
    with patch("ap_cull_light.cull_lights.logger") as mock_logger:
        cull_lights.cull_lights(
            source_dir=str(tmp_path / "source"),
            reject_dir=str(tmp_path / "reject"),
            max_hfr=2.5,
        )
    assert "No light frames found" in str(mock_logger.warning.call_args)


@patch("ap_common.get_filtered_metadata")
@patch("ap_cull_light.cull_lights.reject_image")
def test_mid_batch_failure_reports_progress(mock_reject, mock_meta, tmp_path):
    mock_meta.return_value = _meta(tmp_path, ["a.fits", "b.fits"])
    mock_reject.side_effect = [None, OSError("disk")]
    with patch("ap_cull_light.cull_lights.logger") as mock_logger:
        with pytest.raises(OSError):
            cull_lights.cull_lights(
                source_dir=str(tmp_path / "source"),
                reject_dir=str(tmp_path / "reject"),
                max_hfr=2.5,
                auto_yes_percent=101,
            )
    assert "1 of 2 moved" in str(mock_logger.error.call_args)


@patch("ap_common.get_filtered_metadata")
def test_zero_light_frames_warns_in_report_only(mock_meta, tmp_path):
    mock_meta.return_value = {}
    with patch("ap_cull_light.cull_lights.logger") as mock_logger:
        cull_lights.cull_lights(
            source_dir=str(tmp_path / "source"),
            reject_dir=str(tmp_path / "reject"),
            max_hfr=2.5,
            report_only_file=str(tmp_path / "report.json"),
        )
    assert "No light frames found" in str(mock_logger.warning.call_args)


@patch("ap_common.get_filtered_metadata")
def test_all_frames_skipped_warns_with_skip_message(mock_meta, tmp_path):
    mock_meta.return_value = _meta(tmp_path, ["a.fits"])
    with patch("ap_cull_light.cull_lights.logger") as mock_logger:
        cull_lights.cull_lights(
            source_dir=str(tmp_path / "source"),
            reject_dir=str(tmp_path / "reject"),
            max_hfr=2.5,
            skip_pattern=re.compile("a"),
        )
    msg = str(mock_logger.warning.call_args)
    assert "skipped by --skip-regex" in msg
    assert "No light frames found" not in msg
