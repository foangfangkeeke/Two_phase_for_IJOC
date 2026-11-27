"""Generate the 13 approved vector figures from the inputs tracked on main."""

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
    "ch03/two-stage-decisions": "two_stage_decisions_redraw",
    "ch03/service-physical-mapping": "physical_service_mapping_redraw",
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
    "phase2-c3": (
        (466.252, 224.734),
        [((58, 219.5, 300, 236), 1.00186, 111.899, 208.203),
         ((0, 15, 311, 203), .982, 0, 0),
         ((307.5, 15, 458.64, 203), .98099, 317.987, .068)],
        [("(a)", 0, 187.207), ("(b)", 317.987, 187.086)],
    ),
    "jurong-opportunities-batteries": (
        (466.252, 190.791),
        [((10, 3.28, 209.5, 177.28), 1.04477, 0, .357),
         ((209.5, 3.28, 365.5, 177.28), 1.04613, 214.009, 0),
         ((366.5, 88.28, 446, 175.28), 1.04982, 382.792, 86.506)],
        [("(a)", 0, 184.739), ("(b)", 214.009, 184.618)],
    ),
    "jurong-charging-reallocation": (
        (466.252, 369.707),
        [((4, 230.76, 446, 343.76), 1.01268, 9.323, 246.63),
         ((4, .76, 446, 228.76), 1.01268, 9.323, 0)],
        [("(a)", 9.323, 363.655), ("(b)", 9.323, 233.483)],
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
    info = subprocess.check_output(["pdfinfo", str(path)], text=True)
    pages = next(line.split()[-1] for line in info.splitlines() if line.startswith("Pages:"))
    images = subprocess.check_output(["pdfimages", "-list", str(path)], text=True)
    fonts = subprocess.check_output(["pdffonts", str(path)], text=True).splitlines()[2:]
    if pages != "1" or images.splitlines()[2:] or not fonts:
        raise ValueError(f"Expected a single vector page with fonts: {path}")
    if any(line.rsplit(None, 5)[-5] != "yes" for line in fonts):
        raise ValueError(f"Expected embedded fonts: {path}")


def reproduce(stage):
    result = stage / "submission"
    for chapter in ("ch03", "ch04", "ch05", "supplement"):
        (result / chapter).mkdir(parents=True)
    for relative, script in DIAGRAMS.items():
        plot(script, "--output", (result / relative).with_suffix(".pdf"))
    plot("chapter5_network_map_busrouter", "--output", stage / "network-map.pdf")
    plot("chapter5_repair_modes_redraw", "--zoom-and-changes", "--output", stage / "phase2-c3.pdf")
    plot("plot_jurong_occupancy_routes", "--output-dir", stage)
    plot("plot_jurong_mechanism", "--output-dir", stage)
    for name in LAYOUTS:
        assemble(stage, name, result / "ch05" / f"{name}.pdf")
    for name in ("jurong-occupancy", "route49-energy-gap"):
        shutil.copyfile(stage / f"{name}.pdf", result / "ch05" / f"{name}.pdf")
    figures = sorted(result.rglob("*.pdf"))
    if len(figures) != 13:
        raise ValueError(f"Expected 13 submission figures, got {len(figures)}")
    for path in figures:
        verify_vector(path)
        print(path.relative_to(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="submission-figures-", dir=output.parent) as directory:
        shutil.copytree(reproduce(Path(directory)), output, dirs_exist_ok=True)
    print(f"Verified 13 vector figures in {output}")


if __name__ == "__main__":
    main()
