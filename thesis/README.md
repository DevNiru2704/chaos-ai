# Thesis

LaTeX source of the minor project report, formatted per the Amity template in `template/`.

| Folder | Contents |
|---|---|
| `overall_team_thesis/` | Team report, submitted by both students, with its compiled PDF `Project_Ananke_Team_Thesis.pdf` |
| `template/` | Blank Amity B.Tech project report template, with its compiled PDF `Amity_Thesis_Template.pdf` |

Rebuild and replace the PDF after any change to the sources.

## Building

The thesis folder is self-contained. On Overleaf, upload the folder as a new project; the compiler is pdfLaTeX and the main document is `main.tex`. Locally:

```bash
cd thesis/overall_team_thesis
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Title, supervisor, HOD, department, submission date and student names are macros at the top of `main.tex`. The data figures are regenerated with `python thesis/overall_team_thesis/make_report_figures.py` from the repository root.
