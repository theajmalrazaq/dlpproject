"""Assemble the Phase 2 Kaggle notebooks from phase2/src/*.cells.

    py phase2/build_notebooks.py   -> phase2/notebooks/phase2_all_tasks.ipynb

One notebook: introduction, Part 0 (setup, src/setup.cells), then Parts 1-6 (src/nb*.cells).
"""
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

HERE = Path(__file__).parent
SRC = HERE / "src"
PARTS = ["nb1_embeddings", "nb2_emotion", "nb3_genre", "nb4_trends", "nb5_streamlit", "nb6_advanced"]
OUT = HERE / "notebooks" / "phase2_all_tasks.ipynb"


def parse(name):
    text = (SRC / f"{name}.cells").read_text(encoding="utf-8")
    cells = []
    for block in text.split("##CELL ")[1:]:
        kind, _, body = block.partition("\n")
        cells.append((kind.strip(), body.strip("\n")))
    out = []
    for kind, body in cells:
        if "##INCLUDE setup" in body:
            pre, _, post = body.partition("##INCLUDE setup")
            if pre.strip():
                out.append((kind, pre.strip("\n")))
            out.append(("include", "setup"))
            if post.strip():
                out.append((kind, post.strip("\n")))
        else:
            out.append((kind, body))
    return out


def expand(cells):
    res = []
    for kind, body in cells:
        if kind == "include":
            res += parse("setup")
        else:
            res.append((kind, body))
    return res


def to_nb(cells):
    nb = new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
        "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True},
    }
    for kind, body in cells:
        nb.cells.append(new_markdown_cell(body) if kind == "md" else new_code_cell(body))
    return nb


def main():
    OUT.parent.mkdir(exist_ok=True)
    cells = []
    for name in PARTS:          # part 1 contains the introduction and the single ##INCLUDE setup
        cells += expand(parse(name))
    assert sum(1 for k, b in cells if b.startswith("# Part 0")) == 1, "setup must appear exactly once"
    nbformat.write(to_nb(cells), OUT)
    print(f"wrote {OUT}  ({len(cells)} cells)")


if __name__ == "__main__":
    main()
