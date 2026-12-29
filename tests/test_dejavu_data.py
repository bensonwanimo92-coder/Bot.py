import json

from model.dejavu_data import examples_for, main


def test_examples_redact_contact_details_and_include_plot_dimensions():
    rows = examples_for({
        "title": "North plot",
        "category": "plot",
        "description": "Contact me at owner@example.com or +254 712 345 678",
        "status": "planned",
        "progress": 20,
        "lengthMetres": 30,
        "widthMetres": 40,
        "areaSqMetres": 1200,
    })
    joined = "\n".join(rows)
    assert len(rows) == 3
    assert "owner@example.com" not in joined
    assert "+254 712 345 678" not in joined
    assert "Plot area square metres: 1200" in joined


def test_export_creates_separate_plan_level_splits(tmp_path, monkeypatch):
    source = tmp_path / "plans.json"
    source.write_text(json.dumps([
        {"title": "House project", "category": "house", "description": "Two bedroom home", "progress": 10},
        {"title": "Farm plot", "category": "plot", "description": "Vegetable garden", "progress": 30,
         "lengthMetres": 30, "widthMetres": 40, "areaSqMetres": 1200},
    ]), encoding="utf-8")
    output = tmp_path / "out"
    monkeypatch.setattr("sys.argv", ["dejavu_data", "--input", str(source), "--output-dir", str(output)])
    main()
    train = json.loads((output / "dejavu_train.jsonl").read_text(encoding="utf-8"))
    valid = json.loads((output / "dejavu_validation.jsonl").read_text(encoding="utf-8"))
    manifest = json.loads((output / "dejavu_manifest.json").read_text(encoding="utf-8"))
    assert train["text"]
    assert valid["text"]
    assert manifest["plans_used"] == 2
    assert manifest["location_included"] is False
    assert manifest["ids_included"] is False
