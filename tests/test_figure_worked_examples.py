from __future__ import annotations

import json
from pathlib import Path

import matplotlib.figure
from matplotlib.text import Text
import pytest

from scripts.pipeline import package_manuscript_figures as package
from scripts.pipeline.render_figure import render_clare_check, validate_observed_example


def observed_example() -> dict[str, int | float]:
    return {
        "observed_case_carriers": 10,
        "observed_control_carriers": 5,
        "observed_case_non_carriers": 20,
        "observed_control_non_carriers": 295,
        "N1": 30,
        "N2": 300,
        "n": 15,
        "x": 1.5,
    }


def test_contract_worked_example_preserves_observed_table(reporting_contract: dict) -> None:
    figures = [
        figure for figure in reporting_contract["figures"].values()
        if figure["stable_id"] == "mixed_table_validation_check"
    ]
    assert len(figures) == 1
    example = figures[0]["render"]
    validate_observed_example(example)
    assert example == observed_example()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("n", 10, r"n must equal a \+ b"),
        ("N1", 31, r"N1 must equal a \+ c"),
        ("N2", 301, r"N2 must equal b \+ d"),
        ("observed_case_carriers", -1, "finite non-negative integer"),
        ("observed_case_carriers", 10.5, "finite non-negative integer"),
        ("observed_control_carriers", float("nan"), "finite non-negative integer"),
    ],
)
def test_renderer_rejects_inconsistent_worked_example_before_plotting(
    field: str, value: float, message: str, tmp_path: Path,
) -> None:
    render = {**observed_example(), field: value}
    output = tmp_path / "invalid.png"
    with pytest.raises(ValueError, match=message):
        render_clare_check({"render": render, "heading": "AF01. Internal heading"}, output)
    assert not output.exists()


@pytest.mark.parametrize(
    ("figure_id", "stem", "heading"),
    [
        ("supplementary_figure_1", "figure01_clare_check", "AF01. Internal heading"),
        ("supplementary_figure_5", "figureS01_leak_residual_validation", "AF09. Internal heading"),
    ],
)
def test_submission_renders_omit_internal_headings_preserving_source_manifest(
    figure_id: str, stem: str, heading: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = tmp_path / "runs" / "contract-check"
    manifest_path = run / "reporter" / "manifests" / f"{stem}.json"
    manifest_path.parent.mkdir(parents=True)
    source_manifest = {"heading": heading, "render": observed_example()}
    manifest_path.write_text(json.dumps(source_manifest), encoding="utf-8")
    sweep_path = run / "inputs" / "sweep" / "sweep_grid.csv"
    sweep_path.parent.mkdir(parents=True)
    sweep_path.write_text(
        "grid_id,N1,N2,n,mean_a,mean_leak\n"
        "balanced,30,300,15,10,-0.027417027417027416\n"
        "imbalanced,30,300,15,5,-0.01154401154401155\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(package, "SOURCE_FIGURE_ROOT", run / "figures")
    saved_text: list[str] = []
    original_savefig = matplotlib.figure.Figure.savefig

    def capture_savefig(fig: matplotlib.figure.Figure, *args: object, **kwargs: object) -> None:
        saved_text.extend(obj.get_text() for obj in fig.findobj(match=Text))
        saved_text.extend(
            cell.get_text().get_text()
            for ax in fig.axes for table in ax.tables for cell in table.get_celld().values()
        )
        original_savefig(fig, *args, **kwargs)

    monkeypatch.setattr(matplotlib.figure.Figure, "savefig", capture_savefig)
    output = tmp_path / f"{figure_id}.png"
    record = package.package_figure(
        {
            "id": figure_id,
            "display_number": 1 if figure_id.endswith("1") else 5,
            "placement": "supplement",
            "source_figures": [stem],
            "output_file": str(output),
        },
        root=tmp_path,
    )

    assert output.is_file()
    assert all("AF01" not in text and "AF09" not in text for text in saved_text)
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == source_manifest
    assert record["sources"][0]["path"] == manifest_path.relative_to(tmp_path).as_posix()
    if figure_id == "supplementary_figure_1":
        # Expected carrier cells now sum to 15 and the fully expected OR remains 1.
        assert {"1.3636", "13.6364", "OR = 1.0000"}.issubset(saved_text)
    else:
        assert record["sources"][1]["path"] == sweep_path.relative_to(tmp_path).as_posix()
