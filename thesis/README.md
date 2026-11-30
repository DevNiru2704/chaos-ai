# Thesis

LaTeX source of the minor project report, formatted per the Amity template in `template/`.

| Folder | Contents |
|---|---|
| `overall_team_thesis/` | Team report, submitted by both students |
| `nirmalya_thesis/` | Individual thesis of Nirmalya Mandal (A91005223001) |
| `ariyan_thesis/` | Individual thesis of MD Ariyan Mondal (A91005223213) |
| `template/` | Blank Amity B.Tech project report template |

The three theses share the same chapters, appendices, figures and references. They differ only in `main.tex` (title page and student macros) and `chapters/frontmatter.tex` (declaration, certificate and acknowledgement). A change to the body text has to be applied to all three folders.

Each thesis folder also holds its compiled PDF (`Project_Ananke_Team_Thesis.pdf`, `Project_Ananke_Nirmalya_Thesis.pdf`, `Project_Ananke_Ariyan_Thesis.pdf`). Rebuild and replace it after any change to the sources.

## Building

Each thesis folder is self-contained. On Overleaf, upload the folder as a new project; the compiler is pdfLaTeX and the main document is `main.tex`. Locally:

```bash
cd thesis/overall_team_thesis
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Title, supervisor, HOD, department, submission date and student names are macros at the top of each `main.tex`. The data figures are regenerated with `python thesis/overall_team_thesis/make_report_figures.py` from the repository root and then copied into `figures/` of the two individual theses.
