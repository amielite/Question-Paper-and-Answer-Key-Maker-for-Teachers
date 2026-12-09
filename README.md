# ExamForge: AI Exam Paper Generator (Streamlit + Gemini)

Teacher uploads study material and gets a ready exam paper.

## Run
```
pip install -r requirements.txt
set GEMINI_API_KEY=your_key        # Windows  (Mac/Linux: export GEMINI_API_KEY=your_key)
streamlit run app.py
```
You can also paste the key in the sidebar. Free key: https://aistudio.google.com

## Files
| File | Purpose |
|---|---|
| app.py | Streamlit UI (Create, Edit, Export, Question bank) |
| generator.py | Gemini prompt, JSON parsing, difficulty balancing, regenerate one question |
| exporter.py | Printable paper + answer key PDFs (ReportLab) |
| bank.py | Question bank in SQLite (question_bank.db, created automatically) |
| style.css | Custom styling injected into the page |

## Features
1. Upload PDF or paste text  2. Choose MCQ / short / long counts and marks
3. Gemini returns questions + answer key as JSON  4. Edit, delete, regenerate any question
5. Download paper and answer key PDFs  6. Question bank saved for reuse
Level up: every question is tagged easy / medium / hard and the paper is balanced by preset or custom percentages.

Note: scanned PDFs with no selectable text can't be read. Change the model name in the sidebar if needed.
