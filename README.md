# PDF-to-Word-Converter

Batch convert PDFs in `PDF-Input/` into editable Microsoft Word `.docx` files in `Output/`.

## Bengali PDF handling

- The converter checks the PDF text layer before choosing a conversion method.
- If a Bengali-heavy PDF has a missing/garbled Bengali Unicode text layer, it uses Tesseract Bengali+English OCR.
- PDFs with a usable text layer continue through `pdf2docx` to preserve tables, images and layout where possible.
- Explicitly delimited TeX (`\\(...\\)`, `$...# PDF-to-Word-Converter

Batch convert PDFs in `PDF-Input/` into editable Microsoft Word `.docx` files in `Output/`.

## Bengali PDF handling

- The converter checks the PDF text layer before choosing a conversion method.
- If a Bengali-heavy PDF has a missing/garbled Bengali Unicode text layer, it uses Tesseract Bengali+English OCR.
- PDFs with a usable text layer continue through `pdf2docx` to preserve tables, images and layout where possible.
, or `$...$`) is converted by MathJax to MathML and then to native editable Word OMML equations.
- Plain OCR math fragments are not guessed into formulas; uncertain OCR remains text to avoid silently changing mathematical meaning.
- OCR output is editable Unicode text. Complex layout, columns, equations and tables still need proofreading.
- Scanned/image-only PDFs are handled by OCR.

## GitHub Actions

1. Add source PDFs to `PDF-Input/`.
2. Open **Actions → Convert PDFs to Word**.
3. Run the workflow. Optionally enable **Force Bengali OCR for every PDF**.
4. Download the `converted-word-documents` artifact from the completed run.
5. Converted Word files are inside the `Output/` folder in the artifact.

The workflow installs Tesseract with Bengali and English language data automatically.

## Run locally on Windows

1. Install Python 3.10+.
2. Install Tesseract OCR and its Bengali (`ben`) and English (`eng`) language data.
3. Install Python packages: `python -m pip install -r requirements.txt`.
4. Put PDFs in `PDF-Input/`.
5. Run `python convert.py` or force OCR with `python convert.py --ocr`.
6. Find DOCX files in `Output/`.

## Project structure

```
PDF-Input/       # Source PDFs
Output/          # Generated DOCX files
convert.py
requirements.txt
.github/workflows/convert-pdfs.yml
```
