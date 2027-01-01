# PDF-to-Word-Converter

Batch convert PDF files in `PDF-Input/` into editable Microsoft Word `.docx` documents.

## Features

- Converts multiple PDFs in one run.
- Uses `pdf2docx` to retain text, images, tables, and page layout where the PDF structure allows.
- Keeps extracted text editable in Word for text-based PDFs.
- Runs locally or through GitHub Actions.
- GitHub Actions uploads converted documents as a downloadable workflow artifact.

## Run on Windows

1. Install Python 3.10 or newer.
2. Clone or download this repository.
3. Open a terminal in the repository folder.
4. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Put PDF files inside `PDF-Input/`.
6. Run:

   ```bash
   python convert.py
   ```

7. Find the Word files in `Word-Output/`.

## Convert selected files

```bash
python convert.py "PDF-Input/sample.pdf"
```

## Run through GitHub Actions

1. Upload PDFs into `PDF-Input/` and commit them.
2. Open the repository's **Actions** tab.
3. Select **Convert PDFs to Word**.
4. If needed, click **Run workflow**.
5. Open the completed run and download the `converted-word-documents` artifact.

## Bengali and scanned PDFs

- Bengali Unicode text in a text-based PDF can remain editable if the source PDF exposes its text correctly.
- Scanned/image-only PDFs need OCR. This initial version does not yet run Bengali OCR, so scanned pages may not produce editable Bengali text.
- Complex columns, equations, tables, and unusual fonts may need manual review. Pixel-perfect conversion cannot be guaranteed.

## Project structure

```
PDF-Input/       # Source PDF files
Word-Output/     # Generated DOCX files (not committed)
convert.py
requirements.txt
.github/workflows/convert-pdfs.yml
```
