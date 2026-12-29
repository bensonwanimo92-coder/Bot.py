"""Static safety checks for the user-facing Colab training notebook."""
import json
from pathlib import Path

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "ask-wanimoo-colab.ipynb"


def test_colab_code_cells_compile_and_private_data_precedes_training():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    code_cells = [
        cell.get("source", "")
        for cell in notebook.get("cells", [])
        if cell.get("cell_type") == "code"
    ]
    for index, source in enumerate(code_cells):
        compile(source, f"{NOTEBOOK.name}:cell-{index}", "exec")

    data_index = next(i for i, source in enumerate(code_cells)
                      if "USE_DEJAVU_DATA = False" in source)
    training_index = next(i for i, source in enumerate(code_cells)
                          if "DATASET_FINGERPRINT" in source)
    assert data_index < training_index
    assert "python_plus_dejavu_train.jsonl" in code_cells[data_index]
    assert "dejavu-private" in code_cells[training_index]
    assert "python-basics" in code_cells[training_index]
