# RiverGuard AI BTP report

This folder contains the editable end-semester report, its source manuscript, and the figures used in the document.

## Files

- `BTP_Final_Report.docx` — editable report for CE4198P, prepared for Kapil Kumar.
- `report_generation/report_source.md` — chapter text, tables, references, and appendices used by the generator.
- `report_generation/generate_report.py` — rebuilds the Word document and project-derived figures.
- `report_generation/artifact.md` — extracted formatting and structure notes from the attached CE4198P guidelines.
- `report_assets/` — project charts, diagrams, IIT Guwahati logo, and screenshots captured from the running RiverGuard dashboard.
- `BTP_Final_Report.pdf` — final exported copy (created after updating Word fields and reviewing the layout).

## Rebuild the DOCX

Run from the project root with the project’s Python environment and report dependencies installed:

```powershell
python report_generation\generate_report.py
```

The generator reads `report_generation/report_source.md` and project data/results, creates or refreshes the figures in `report_assets/`, and writes `BTP_Final_Report.docx`.

## Refresh fields and export the PDF

Open `BTP_Final_Report.docx` in Microsoft Word. Select the document contents with **Ctrl+A**, press **F9** to refresh the table of contents, lists of tables/figures, captions, and page fields, then save. Export or Save As to `BTP_Final_Report.pdf` using Word’s PDF option. Page numbering uses lower-case Roman numerals for preliminary pages and Arabic numerals from Chapter 1 onward.

The DOCX contains 9 chapters, 6 appendices (A–F), 28 figures, and 12 tables. The reference list and figure/table captions are generated from the source manuscript. Project screenshots in Appendix F show real views of the Streamlit dashboard; other visuals are generated from repository data, model outputs, or implementation structure.

## Before submission

- Replace `[Insert Roll Number]` with the student’s official roll number.
- Complete the signature/date lines as required by the department. No signature has been fabricated.
- Recheck the exported PDF after any edits that change page breaks, headings, captions, or tables; update Word fields again before the final export.

The attached CE4198P guideline document was used as a formatting and structure reference. It is not used as a source for project claims or results.
