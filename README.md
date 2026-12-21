# 🔬 MediLens – Medical Report Explainer (Groq)

Upload a lab report PDF and get your results explained in plain language: a clear table with every value marked **High / Low / Normal**, what out-of-range values can mean, questions to ask your doctor, and a chat for follow-up questions.

> ⚠️ MediLens is for general understanding only. It is **not** a diagnosis or a substitute for professional medical advice. Always review your results with your doctor.

## 🚀 How to use it

### Option 1 – Use the web app (no setup)
👉 **Live app: _coming soon_** <!-- replace with your Streamlit link -->

1. Upload your lab report PDF, or paste the report text.
2. Click **Analyze**. No report handy? Click **Try sample**.
3. Read the results table and explanation, then ask follow-up questions in the chat.

### Option 2 – Run the notebook in Google Colab
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/dinesh-dk23/medilens-report-explainer/blob/main/MediLens_Report_Explainer.ipynb)

1. Click the **Open in Colab** button above.
2. Get a free API key at [console.groq.com/keys](https://console.groq.com/keys).
3. In Colab, click the 🔑 **Secrets** icon, add `GROQ_API_KEY`, and turn on *Notebook access*.
4. Click **Runtime → Run all**. The notebook creates a fictional sample report, analyzes it, and checks its own accuracy. Section 11 lets you upload your own report.

### Option 3 – Make your own copy
Click **Fork** at the top of this page, then deploy your copy on Streamlit Community Cloud (steps below) with your own Groq API key.

## How it works

```
PDF ──► 1. Extract (LLM → JSON) ──► 2. Flag (Python rules) ──► 3. Explain (LLM + knowledge base) ──► Q&A chat
```

1. **Extract** – the LLM reads the raw PDF text (which is often messy, one cell per line) and returns structured JSON: test name, value, unit and reference range. Patient names and IDs are left out.
2. **Flag** – plain Python, not AI, compares each value with the report's own reference range (`12.0 - 15.5`, `< 200`, `> 40`, …) and marks it High / Low / Normal. Values that are far outside safe limits (e.g. potassium, sodium, blood sugar) trigger an urgent "contact your doctor today" warning.
3. **Explain** – a built-in **knowledge base of 46 common lab tests** (blood count, sugar, lipids, kidney, liver, thyroid, vitamins) is retrieved for the tests in the report and given to the LLM, so explanations are grounded in reference text (a simple form of RAG).

### Why flags are computed with code
Language models can make arithmetic slips. Comparing numbers against ranges in Python makes the High/Low flags reliable and testable. The notebook includes an accuracy check against the sample report's lab flags.

## Features

- 📄 PDF upload or pasted text
- 🔴🔵🟢 Results table with High / Low / Normal flags and a "show only out-of-range" filter
- 🚨 Critical-value warnings
- 💡 Plain-language explanation with questions to ask your doctor
- 💬 Follow-up chat about your own results
- 🔒 No patient names or IDs in the extracted results; nothing is stored by the app

## Files

| File | What it is |
|---|---|
| `MediLens_Report_Explainer.ipynb` | Colab notebook: step-by-step build, sample report, accuracy check, upload your own report |
| `streamlit_app.py` | Streamlit web app |
| `requirements.txt` | Python packages for the web app |

## Deploy for free on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app**, choose this repository, branch `main`, main file `streamlit_app.py`.
3. Under **Advanced settings → Secrets**, add:
   ```toml
   GROQ_API_KEY = "gsk_your_key_here"
   ```
4. Click **Deploy**.

## Run locally

```bash
pip install -r requirements.txt
mkdir -p .streamlit && echo 'GROQ_API_KEY = "gsk_your_key_here"' > .streamlit/secrets.toml
streamlit run streamlit_app.py
```

Never commit your API key or the `.streamlit/secrets.toml` file to GitHub.

## Limitations

- Scanned or photographed reports have no text layer; paste the values instead.
- Results depend on the report's own reference ranges. Ranges vary by lab, age and sex.
- The knowledge base covers 46 common tests; other tests are flagged but explained more briefly.

## Tech stack

Python · Groq API (gpt-oss / Llama) · pypdf · Streamlit · Google Colab

---
Related project: [MediGuide – Healthcare Chatbot](https://github.com/dinesh-dk23/mediguide-healthcare-chatbot)
