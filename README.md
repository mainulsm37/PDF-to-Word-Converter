# PDF-to-Word-Converter

Batch convert PDFs in `PDF-Input/` into editable Microsoft Word `.docx` files in `Output/`.

## Bengali PDF handling

- The converter checks the PDF text layer before choosing a conversion method.
- If a Bengali-heavy PDF has a missing or garbled Bengali Unicode text layer, it uses Tesseract Bengali+English OCR.
- PDFs with a usable text layer continue through `pdf2docx` to preserve layout where possible.
- On OCR pages, likely standalone mathematical lines are detected and passed to pix2tex for image-to-LaTeX recognition.
- Recognized TeX is converted by MathJax to MathML and then to native editable Word OMML equations.
- Formula recognition is heuristic and may miss formulas embedded in Bengali sentences, tables, diagrams, or unusual layouts. Always proofread mathematical results; original OCR text is retained when recognition fails.

## GitHub Actions

1. Add source PDFs to `PDF-Input/`.
2. Open **Actions → Convert PDFs to Word**.
3. Run the workflow.
4. Download the `converted-word-documents` artifact from the completed run.
5. Converted Word files are inside the `Output/` folder in the artifact.

The workflow installs Tesseract with Bengali and English language data, pix2tex, MathJax, and the Word equation conversion dependencies.

## Run locally on Windows

1. Install Python 3.10+ and Node.js 20.
2. Install Tesseract OCR with Bengali (`ben`) and English (`eng`) language data.
3. Install Python packages: `python -m pip install -r requirements.txt`.
4. Install math OCR: `python -m pip install pix2tex`.
5. Install the MathJax bridge dependencies: `npm install`.
6. Put PDFs in `PDF-Input/`.
7. Run `python convert.py`.
8. Find DOCX files in `Output/`.

## Project structure

```
PDF-Input/
Output/
convert.py
math_ocr.py
math_equations.py
mathjax_bridge.mjs
package.json
requirements.txt
.github/workflows/convert-pdfs.yml
```
