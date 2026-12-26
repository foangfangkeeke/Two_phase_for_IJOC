"""Reproduce the nine plots and include the supplied introductory figure."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "manuscript/figure-scripts"
DEFAULT_OUTPUT = ROOT / "outputs/submission_figures"

DIAGRAMS = {
    "ch03/duty-chain": "duty_chain_redraw",
    "ch04/two-phase-framework": "two_phase_framework_redraw",
    "ch04/repair-search": "repair_search_example_redraw",
    "supplement/station-visits": "chapter5_station_visits_heatmap",
    "ch05/cost-sensitivity": "plot_cost_sensitivity",
}

# PDF points. Each panel uses (viewport, scale, x, y); label positions are baselines.
LAYOUTS = {
    "network-map": (
        (280.8, 325),
        [((0, 10.014692, 280.8, 335.014692), 1, 0, 0)],
        [],
    ),

}


def plot(script, *args):
    subprocess.run([sys.executable, str(SCRIPTS / f"{script}.py"), *map(str, args)],
                   cwd=ROOT, check=True)


def place(content, x, y):
    return rf"\hbox to 0pt{{\kern {x}bp\raise {y}bp\hbox{{{content}}}\hss}}"


def assemble(stage, name, target):
    (width, height), panels, labels = LAYOUTS[name]
    elements = []
    for viewport, scale, x, y in panels:
        crop = " ".join(map(str, viewport))
        graphic = rf"\includegraphics[viewport={crop},clip,scale={scale}]{{{name}.pdf}}"
        elements.append(place(graphic, x, y))
    for label, x, y in labels:
        elements.append(place(label, x, y))
    body = "%\n".join(elements)
    tex = stage / f"layout-{name}.tex"
    tex.write_text(
        "\\documentclass[9pt]{extarticle}\n"
        "\\usepackage{graphicx}\n"
        "\\usepackage{newtxtext}\n"
        "\\begin{document}\n"
        f"\\pdfpagewidth={width}bp\\pdfpageheight={height}bp\n"
        "\\hoffset=-1in\\voffset=-1in\\pagestyle{empty}\n"
        f"\\shipout\\vbox to {height}bp{{\\vss\\hbox to {width}bp{{%\n{body}%\n\\hss}}}}\n"
        "\\end{document}\n",
        encoding="ascii",
    )
    subprocess.run(["pdflatex", "-halt-on-error", "-interaction=batchmode", tex.name],
                   cwd=stage, check=True)
    shutil.copyfile(tex.with_suffix(".pdf"), target)


def verify_vector(path):
    # Metadata may use the host locale. Only the ASCII headers are needed here.
    info = subprocess.check_output(["pdfinfo", str(path)])
    pages = next(line.split()[-1] for line in info.splitlines() if line.startswith(b"Pages:"))
    images = subprocess.check_output(["pdfimages", "-list", str(path)])
    fonts = subprocess.check_output(["pdffonts", str(path)]).splitlines()[2:]
    if pages != b"1" or images.splitlines()[2:] or not fonts:
        raise ValueError(f"Expected a single vector page with fonts: {path}")
    if any(line.rsplit(None, 5)[-5] != b"yes" for line in fonts):
        raise ValueError(f"Expected embedded fonts: {path}")


def reproduce(stage):
    result = stage / "submission"
    for chapter in ("ch03", "ch04", "ch05", "supplement"):
        (result / chapter).mkdir(parents=True)
    for relative, script in DIAGRAMS.items():
        plot(script, "--output", (result / relative).with_suffix(".pdf"))
    plot("chapter5_network_map_busrouter", "--output", stage / "network-map.pdf")
    plot("chapter5_repair_modes_redraw", "--zoom-and-changes", "--output", result / "ch05/phase2-c3.pdf")
    plot("plot_jurong_planning", "--output-dir", result / "ch05")
    assemble(stage, "network-map", result / "ch05/network-map.pdf")
    figures = sorted(result.rglob("*.pdf"))
    if len(figures) != 9:
        raise ValueError(f"Expected 9 vector figures, got {len(figures)}")
    for path in figures:
        verify_vector(path)
        print(path.relative_to(result))
    # Figure 1 contains a photograph and is supplied as a finished PDF.
    shutil.copyfile(ROOT / "manuscript/figures/DWC_intro.pdf", result / "DWC_intro.pdf")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="submission-figures-", dir=output.parent) as directory:
        shutil.copytree(reproduce(Path(directory)), output, dirs_exist_ok=True)
    print(f"Verified 9 vector figures and included DWC_intro.pdf in {output}")


if __name__ == "__main__":
    main()
