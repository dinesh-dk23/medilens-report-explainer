"""MediLens – Medical Report Explainer (Groq + Streamlit).
Upload a lab report PDF and get a results table, a plain-language explanation and a follow-up chat."""
import os
import streamlit as st
from groq import Groq

st.set_page_config(page_title="MediLens – Lab Report Explainer", page_icon="🔬", layout="wide")

# API key: Streamlit Cloud -> App settings -> Secrets:  GROQ_API_KEY = "gsk_..."
try:
    API_KEY = st.secrets["GROQ_API_KEY"]
except Exception:
    API_KEY = os.environ.get("GROQ_API_KEY")
if not API_KEY:
    st.error("GROQ_API_KEY is missing. Add it in your app's Settings → Secrets.")
    st.stop()

@st.cache_resource
def get_client_and_model(key):
    c = Groq(api_key=key)
    available = sorted(m.id for m in c.models.list().data)
    preferred = ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "openai/gpt-oss-20b", "llama-3.1-8b-instant"]
    chat_models = [m for m in available if not any(x in m for x in ("whisper", "guard", "tts", "orpheus"))]
    return c, next((m for m in preferred if m in available), chat_models[0])

client, MODEL = get_client_and_model(API_KEY)

# gpt-oss models "think" before answering, and that thinking uses part of the token budget.
# Keep the thinking short so answers aren't cut off mid-sentence.
EXTRA_ARGS = {"reasoning_effort": "low"} if MODEL.startswith("openai/gpt-oss") else {}



# ---------- Knowledge base: plain-language info about common lab tests ----------
# The explainer looks up each test here and passes the matching entries to the model,
# so explanations are grounded in this reference text instead of the model's memory alone.
LAB_KB = {
    "hemoglobin": {
        "aliases": ["hemoglobin", "haemoglobin", "hb", "hgb"],
        "about": "Protein in red blood cells that carries oxygen around the body.",
        "low": "Can point to anemia, often from iron, vitamin B12 or folate deficiency, blood loss, or chronic illness. May cause tiredness, weakness or breathlessness.",
        "high": "Can be seen with dehydration, smoking, living at high altitude, lung or heart conditions, or rarely a bone-marrow disorder.",
    },
    "hematocrit": {
        "aliases": ["hematocrit", "haematocrit", "hct", "pcv", "packed cell volume"],
        "about": "Percentage of your blood volume made up of red blood cells.",
        "low": "Usually moves together with hemoglobin; low values suggest anemia or blood loss.",
        "high": "Often due to dehydration; can also occur with smoking, lung disease or high altitude.",
    },
    "rbc": {
        "aliases": ["rbc", "rbc count", "red blood cell count", "red blood cells", "total rbc count", "erythrocyte count"],
        "about": "Number of red blood cells, which carry oxygen.",
        "low": "Can indicate anemia, nutritional deficiency, blood loss or bone-marrow problems.",
        "high": "Can occur with dehydration, smoking, lung or heart disease, or high altitude.",
    },
    "wbc": {
        "aliases": ["wbc", "wbc count", "white blood cell count", "total leucocyte count", "tlc", "total wbc count", "leukocyte count", "total leukocyte count"],
        "about": "Number of white blood cells, which fight infection.",
        "low": "Can occur with some viral infections, certain medicines, autoimmune conditions or bone-marrow problems; may raise infection risk.",
        "high": "Commonly due to infection or inflammation; also stress, smoking, steroids, or rarely blood disorders.",
    },
    "platelets": {
        "aliases": ["platelet count", "platelets", "plt", "thrombocyte count"],
        "about": "Cell fragments that help blood clot.",
        "low": "Can occur with viral infections (such as dengue), some medicines, liver disease or immune conditions; very low levels raise bleeding risk.",
        "high": "Often a reaction to infection, inflammation, iron deficiency or recent surgery; rarely a bone-marrow disorder.",
    },
    "mcv": {
        "aliases": ["mcv", "mean corpuscular volume", "mean cell volume"],
        "about": "Average size of your red blood cells.",
        "low": "Small red cells are often seen with iron deficiency or thalassemia trait.",
        "high": "Large red cells can be seen with vitamin B12 or folate deficiency, alcohol use, liver disease or thyroid problems.",
    },
    "mch": {
        "aliases": ["mch", "mean corpuscular hemoglobin", "mean corpuscular haemoglobin"],
        "about": "Average amount of hemoglobin in each red blood cell.",
        "low": "Often seen with iron deficiency or thalassemia trait.",
        "high": "Often seen with vitamin B12 or folate deficiency.",
    },
    "mchc": {
        "aliases": ["mchc", "mean corpuscular hemoglobin concentration", "mean corpuscular haemoglobin concentration"],
        "about": "Concentration of hemoglobin inside red blood cells.",
        "low": "Commonly seen with iron deficiency anemia.",
        "high": "Uncommon; can occur with certain inherited red-cell conditions or sample issues.",
    },
    "rdw": {
        "aliases": ["rdw", "rdw-cv", "red cell distribution width"],
        "about": "How much your red blood cells vary in size.",
        "low": "Usually not significant.",
        "high": "Suggests mixed red-cell sizes, common in iron, B12 or folate deficiency.",
    },
    "neutrophils": {
        "aliases": ["neutrophils", "neutrophil", "polymorphs", "neutrophil count"],
        "about": "The most common white blood cell, first responders to bacterial infection.",
        "low": "Can occur with some viral infections, medicines or bone-marrow problems; raises infection risk.",
        "high": "Usually bacterial infection, inflammation, stress or steroid use.",
    },
    "lymphocytes": {
        "aliases": ["lymphocytes", "lymphocyte", "lymphocyte count"],
        "about": "White blood cells important for fighting viruses and for immune memory.",
        "low": "Can occur with stress, steroids, some infections or immune conditions.",
        "high": "Often seen with viral infections; rarely a blood disorder.",
    },
    "eosinophils": {
        "aliases": ["eosinophils", "eosinophil"],
        "about": "White blood cells involved in allergies and fighting parasites.",
        "low": "Usually not significant.",
        "high": "Commonly due to allergies, asthma, eczema or parasitic infections.",
    },
    "esr": {
        "aliases": ["esr", "erythrocyte sedimentation rate"],
        "about": "A general marker of inflammation in the body.",
        "low": "Usually not significant.",
        "high": "Non-specific: infection, inflammation, autoimmune conditions, anemia, pregnancy or older age can raise it.",
    },
    "crp": {
        "aliases": ["crp", "c-reactive protein", "c reactive protein", "hs-crp", "hscrp"],
        "about": "A protein made by the liver that rises with inflammation or infection.",
        "low": "Normal; low inflammation.",
        "high": "Suggests infection or inflammation somewhere in the body; hs-CRP is also used for heart-risk assessment.",
    },
    "glucose_fasting": {
        "aliases": ["fasting blood sugar", "fbs", "fasting glucose", "fasting plasma glucose", "glucose fasting", "blood sugar fasting", "fpg", "glucose (fasting)"],
        "about": "Blood sugar after not eating for at least 8 hours.",
        "low": "Low blood sugar (hypoglycemia) can cause shakiness, sweating or confusion; can occur with diabetes medicines or long fasting.",
        "high": "Can indicate prediabetes or diabetes; usually confirmed with repeat testing or HbA1c.",
    },
    "glucose_pp": {
        "aliases": ["postprandial blood sugar", "ppbs", "post prandial glucose", "glucose pp", "pp blood sugar", "blood sugar pp", "glucose (pp)"],
        "about": "Blood sugar about 2 hours after a meal.",
        "low": "Uncommon; can occur with some medicines.",
        "high": "Can indicate the body is not handling sugar well (prediabetes or diabetes).",
    },
    "glucose_random": {
        "aliases": ["random blood sugar", "rbs", "random glucose", "glucose random", "glucose"],
        "about": "Blood sugar measured at any time of day.",
        "low": "Low blood sugar can cause shakiness, sweating or confusion.",
        "high": "Very high random values can suggest diabetes and need follow-up testing.",
    },
    "hba1c": {
        "aliases": ["hba1c", "glycated hemoglobin", "glycosylated hemoglobin", "a1c", "glycated haemoglobin"],
        "about": "Average blood sugar over the past 2–3 months.",
        "low": "Rarely a concern; can be affected by anemia or blood loss.",
        "high": "Commonly used cut-offs: 5.7–6.4% suggests prediabetes and 6.5% or above suggests diabetes (diagnosis needs a doctor's confirmation).",
    },
    "cholesterol_total": {
        "aliases": ["total cholesterol", "cholesterol total", "serum cholesterol", "cholesterol", "s. cholesterol"],
        "about": "Total amount of cholesterol (a fat) in the blood.",
        "low": "Usually not a concern; very low levels can occur with malnutrition or hyperthyroidism.",
        "high": "Raises long-term risk of heart disease and stroke, especially with high LDL; diet, exercise, genetics and thyroid function play a role.",
    },
    "ldl": {
        "aliases": ["ldl", "cholesterol ldl", "ldl cholesterol", "ldl-c", "low density lipoprotein", "ldl cholesterol direct", "ldl-cholesterol"],
        "about": "'Bad' cholesterol that can build up in artery walls.",
        "low": "Generally good for heart health.",
        "high": "Raises risk of heart disease and stroke; often improved with diet, exercise and sometimes medicine.",
    },
    "hdl": {
        "aliases": ["hdl", "cholesterol hdl", "hdl cholesterol", "hdl-c", "high density lipoprotein", "hdl-cholesterol"],
        "about": "'Good' cholesterol that helps remove other cholesterol from the blood.",
        "low": "Low HDL is linked to higher heart-disease risk; exercise and quitting smoking can raise it.",
        "high": "Usually considered protective.",
    },
    "triglycerides": {
        "aliases": ["triglycerides", "tg", "serum triglycerides", "triglyceride"],
        "about": "A type of fat in the blood that stores energy from food.",
        "low": "Usually not a concern.",
        "high": "Linked to heart disease risk; often raised by sugary or fatty food, alcohol, obesity, diabetes or not fasting before the test. Very high levels can affect the pancreas.",
    },
    "vldl": {
        "aliases": ["vldl", "cholesterol vldl", "vldl cholesterol", "very low density lipoprotein"],
        "about": "A type of cholesterol carrier closely linked to triglycerides.",
        "low": "Usually not a concern.",
        "high": "Usually rises with triglycerides; linked to heart disease risk.",
    },
    "creatinine": {
        "aliases": ["creatinine", "serum creatinine", "s. creatinine", "creatinine serum"],
        "about": "Waste product from muscles that healthy kidneys filter out.",
        "low": "Usually due to low muscle mass; rarely significant.",
        "high": "Can suggest reduced kidney function, dehydration, high-protein intake or some medicines.",
    },
    "urea": {
        "aliases": ["urea", "blood urea", "serum urea", "bun", "blood urea nitrogen", "urea nitrogen"],
        "about": "Waste product from protein breakdown, removed by the kidneys.",
        "low": "Can occur with low protein intake or liver disease.",
        "high": "Can occur with dehydration, high-protein diet, kidney problems or bleeding in the gut.",
    },
    "uric_acid": {
        "aliases": ["uric acid", "serum uric acid", "s. uric acid"],
        "about": "Waste product from breaking down purines found in some foods.",
        "low": "Usually not significant.",
        "high": "Can cause gout or kidney stones; linked to diet (red meat, seafood, alcohol, sugary drinks), kidney function and some medicines.",
    },
    "egfr": {
        "aliases": ["egfr", "estimated gfr", "glomerular filtration rate", "gfr"],
        "about": "An estimate of how well your kidneys filter blood (higher is better).",
        "low": "Suggests reduced kidney function; the degree matters and doctors look at the trend over time.",
        "high": "Usually not a concern.",
    },
    "sodium": {
        "aliases": ["sodium", "na", "serum sodium", "s. sodium", "na+"],
        "about": "Electrolyte that controls fluid balance and nerve function.",
        "low": "Can occur with vomiting, diarrhea, some medicines (like diuretics), drinking too much water, or heart, liver or kidney conditions.",
        "high": "Usually due to dehydration or not drinking enough water.",
    },
    "potassium": {
        "aliases": ["potassium", "k", "serum potassium", "s. potassium", "k+"],
        "about": "Electrolyte essential for heart rhythm and muscle function.",
        "low": "Can occur with vomiting, diarrhea or diuretics; may cause cramps or weakness, and very low levels affect heart rhythm.",
        "high": "Can occur with kidney problems or some medicines; a damaged (hemolyzed) sample can falsely raise it. Very high levels can affect heart rhythm.",
    },
    "chloride": {
        "aliases": ["chloride", "cl", "serum chloride", "cl-"],
        "about": "Electrolyte that works with sodium to keep fluid balance.",
        "low": "Can occur with vomiting or some medicines.",
        "high": "Often due to dehydration or certain kidney conditions.",
    },
    "calcium": {
        "aliases": ["calcium", "serum calcium", "s. calcium", "ca", "total calcium"],
        "about": "Mineral important for bones, muscles, nerves and heart.",
        "low": "Can occur with vitamin D deficiency, low albumin, kidney disease or low parathyroid hormone.",
        "high": "Can occur with overactive parathyroid glands, excess vitamin D or calcium supplements, or some other conditions.",
    },
    "alt": {
        "aliases": ["alt", "sgpt", "alanine aminotransferase", "alt (sgpt)", "sgpt (alt)", "alanine transaminase"],
        "about": "Liver enzyme; rises when liver cells are irritated or damaged.",
        "low": "Not a concern.",
        "high": "Can occur with fatty liver, alcohol, viral hepatitis, some medicines or supplements, or heavy exercise.",
    },
    "ast": {
        "aliases": ["ast", "sgot", "aspartate aminotransferase", "ast (sgot)", "sgot (ast)", "aspartate transaminase"],
        "about": "Enzyme found in the liver, heart and muscles.",
        "low": "Not a concern.",
        "high": "Can occur with liver conditions, alcohol, muscle injury or heavy exercise.",
    },
    "alp": {
        "aliases": ["alp", "alkaline phosphatase", "alk phos"],
        "about": "Enzyme from the liver, bile ducts and bones.",
        "low": "Usually not significant; occasionally linked to nutritional deficiency.",
        "high": "Can occur with bile-duct blockage, liver conditions, bone growth (normal in children and teens) or bone disorders.",
    },
    "bilirubin_total": {
        "aliases": ["total bilirubin", "bilirubin total", "bilirubin", "serum bilirubin", "s. bilirubin total"],
        "about": "Yellow pigment from the normal breakdown of red blood cells, processed by the liver.",
        "low": "Not a concern.",
        "high": "Can cause yellow skin or eyes (jaundice); occurs with liver conditions, bile-duct blockage, breakdown of red cells, or the harmless Gilbert's syndrome.",
    },
    "bilirubin_direct": {
        "aliases": ["direct bilirubin", "bilirubin direct", "conjugated bilirubin", "bilirubin conjugated"],
        "about": "The part of bilirubin that the liver has already processed.",
        "low": "Not a concern.",
        "high": "Can suggest a liver condition or a blockage in the bile ducts.",
    },
    "bilirubin_indirect": {
        "aliases": ["indirect bilirubin", "bilirubin indirect", "unconjugated bilirubin", "bilirubin unconjugated"],
        "about": "The part of bilirubin not yet processed by the liver.",
        "low": "Not a concern.",
        "high": "Can occur with faster breakdown of red blood cells or the harmless Gilbert's syndrome.",
    },
    "albumin": {
        "aliases": ["albumin", "serum albumin", "s. albumin"],
        "about": "Main protein made by the liver; keeps fluid in blood vessels.",
        "low": "Can occur with liver disease, kidney protein loss, malnutrition or long-term illness.",
        "high": "Usually due to dehydration.",
    },
    "total_protein": {
        "aliases": ["total protein", "serum total protein", "protein total", "s. total protein"],
        "about": "Total amount of albumin and globulin proteins in the blood.",
        "low": "Can occur with liver or kidney disease or malnutrition.",
        "high": "Can occur with dehydration, chronic inflammation or infection.",
    },
    "tsh": {
        "aliases": ["tsh", "thyroid stimulating hormone", "s. tsh", "tsh ultrasensitive", "ultrasensitive tsh"],
        "about": "Hormone from the pituitary gland that tells the thyroid how much hormone to make.",
        "low": "Often means the thyroid is overactive (hyperthyroidism), or too much thyroid medicine.",
        "high": "Often means the thyroid is underactive (hypothyroidism); may cause tiredness, weight gain or feeling cold.",
    },
    "t4": {
        "aliases": ["free t4", "ft4", "t4", "thyroxine", "total t4", "free thyroxine"],
        "about": "Main hormone made by the thyroid gland.",
        "low": "Suggests an underactive thyroid.",
        "high": "Suggests an overactive thyroid.",
    },
    "t3": {
        "aliases": ["free t3", "ft3", "t3", "triiodothyronine", "total t3"],
        "about": "Active thyroid hormone.",
        "low": "Can occur with an underactive thyroid or during illness.",
        "high": "Suggests an overactive thyroid.",
    },
    "vitamin_d": {
        "aliases": ["vitamin d", "25-oh vitamin d", "25 hydroxy vitamin d", "vitamin d3", "25(oh)d", "vit d", "25-hydroxy vitamin d", "vitamin d total"],
        "about": "Vitamin needed for strong bones and muscles; made in the skin with sunlight.",
        "low": "Very common; linked to limited sun exposure. Can contribute to bone pain, muscle weakness and tiredness.",
        "high": "Usually from taking high-dose supplements; very high levels can raise calcium.",
    },
    "vitamin_b12": {
        "aliases": ["vitamin b12", "b12", "cobalamin", "vit b12", "cyanocobalamin"],
        "about": "Vitamin needed for nerves and making red blood cells.",
        "low": "Common in vegetarians/vegans, older adults and people taking metformin or acid-reducing medicines; can cause tiredness, tingling or anemia.",
        "high": "Usually from supplements; rarely linked to liver or blood conditions.",
    },
    "ferritin": {
        "aliases": ["ferritin", "serum ferritin", "s. ferritin"],
        "about": "Protein that stores iron; reflects your iron reserves.",
        "low": "Shows low iron stores, the most common cause of anemia.",
        "high": "Can occur with inflammation, infection, liver disease or iron overload.",
    },
    "iron": {
        "aliases": ["iron", "serum iron", "s. iron"],
        "about": "Amount of iron circulating in the blood.",
        "low": "Can indicate iron deficiency, often from diet or blood loss.",
        "high": "Can occur with iron supplements or iron-overload conditions.",
    },
}

# Very abnormal values that need prompt medical attention.
# (test key, unit must contain, critical low, critical high) — only used when units match.
CRITICAL_LIMITS = {
    "potassium": ("mmol", 2.8, 6.2),
    "sodium": ("mmol", 120, 160),
    "glucose_fasting": ("mg", 50, 400),
    "glucose_random": ("mg", 50, 400),
    "glucose_pp": ("mg", 50, 400),
    "hemoglobin": ("g/dl", 7.0, 20.0),
    "calcium": ("mg", 6.5, 13.0),
}


# ---------- Reading reports, checking ranges, looking up tests ----------
import re, difflib
from pypdf import PdfReader

def extract_pdf_text(file):
    """Return the text of a PDF (path or file-like object). Scanned/photo PDFs have no text layer."""
    reader = PdfReader(file)
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()

_NUM = r"[-+]?\d*\.?\d+"

def parse_number(value):
    """First number in a value like '11.2', '< 0.5' or '1,50,000'. None if not numeric (e.g. 'Negative')."""
    if value is None:
        return None
    m = re.search(_NUM, str(value).replace(",", ""))
    return float(m.group()) if m else None

def parse_range(text):
    """Parse a reference range into (low, high). Either side may be None. Returns None if unreadable."""
    if not text:
        return None
    t = str(text).replace(",", "").replace("–", "-").replace("—", "-").lower()
    m = re.search(rf"({_NUM})\s*(?:-|to)\s*({_NUM})", t)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        return (lo, hi) if lo <= hi else (hi, lo)
    m = re.search(rf"(?:<=|<|≤|less than|up to|upto|below)\s*({_NUM})", t)
    if m:
        return (None, float(m.group(1)))
    m = re.search(rf"(?:>=|>|≥|more than|greater than|above)\s*({_NUM})", t)
    if m:
        return (float(m.group(1)), None)
    return None

def _norm(name):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+]+", " ", str(name).lower())).strip()

def lookup_test(name):
    """Find the knowledge-base key for a test name, or None."""
    n = _norm(name)
    if not n or "ratio" in n:
        return None
    words = f" {n} "
    best, best_len = None, 0
    for key, info in LAB_KB.items():
        for alias in info["aliases"]:
            a = _norm(alias)
            if n == a:
                return key
            if f" {a} " in words and len(a) > best_len:
                best, best_len = key, len(a)
    if best:
        return best
    all_aliases = {_norm(a): k for k, info in LAB_KB.items() for a in info["aliases"] if len(a) > 3}
    close = difflib.get_close_matches(n, list(all_aliases), n=1, cutoff=0.85)
    return all_aliases[close[0]] if close else None

def flag_result(test):
    """Add 'status' (HIGH / LOW / NORMAL / CHECK) and 'critical' to one extracted test, using the report's own range."""
    value = parse_number(test.get("value"))
    rng = parse_range(test.get("reference_range"))
    status = "CHECK"
    if value is not None and rng:
        lo, hi = rng
        ref = max(abs(x) for x in rng if x is not None) or 1
        if value > ref * 50 or (value != 0 and value < ref / 1000):
            status = "CHECK"                            # probably a unit mismatch (e.g. 150000 vs "1.5-4.5 lakhs")
        elif lo is not None and value < lo:
            status = "LOW"
        elif hi is not None and value > hi:
            status = "HIGH"
        else:
            status = "NORMAL"
    elif value is None and test.get("value") and test.get("reference_range") and \
            _norm(test["value"]) == _norm(test["reference_range"]):
        status = "NORMAL"                               # e.g. value "Negative", range "Negative"
    elif test.get("report_flag"):                      # fall back to the lab's own H/L marker
        f = str(test["report_flag"]).strip().upper()
        status = {"H": "HIGH", "HIGH": "HIGH", "L": "LOW", "LOW": "LOW", "N": "NORMAL", "NORMAL": "NORMAL"}.get(f, "CHECK")
    key = lookup_test(test.get("name", ""))
    critical = False
    if key in CRITICAL_LIMITS and value is not None:
        unit_part, c_lo, c_hi = CRITICAL_LIMITS[key]
        if unit_part in str(test.get("unit", "")).lower().replace(" ", ""):
            critical = value < c_lo or value > c_hi
    return {**test, "numeric_value": value, "status": status, "critical": critical, "kb_key": key}

def flag_all(tests):
    return [flag_result(t) for t in tests]

STATUS_ICON = {"HIGH": "🔴 High", "LOW": "🔵 Low", "NORMAL": "🟢 Normal", "CHECK": "⚪ Check"}


# ---------- AI steps: extract → explain → answer questions ----------
import json

# Step 1 system prompt: turn messy report text into clean structured data
EXTRACT_PROMPT = """You extract lab test results from medical report text.

Return ONLY JSON in this exact format:
{"report_type": "<e.g. Complete Blood Count, Lipid Profile, or Mixed>",
 "tests": [{"name": "<test name as written>", "value": "<result as written>", "unit": "<unit or empty>",
            "reference_range": "<reference/normal range as written, or empty>", "report_flag": "<H, L or empty>"}]}

Rules:
- Include every test result you can find. Copy values, units and ranges exactly as written; do not convert units.
- If a range has several categories (e.g. Desirable/Borderline/High), use the desirable/normal one.
- Do NOT include patient names, IDs, phone numbers, addresses, doctor names or lab names.
- Do not invent results. If there are no lab results in the text, return {"report_type": "none", "tests": []}."""

# Step 2 system prompt: explain the results to a patient
EXPLAIN_PROMPT = """You are MediLens, a friendly assistant that explains medical lab reports in plain, simple language.

You receive (1) the extracted results with a STATUS that was calculated by comparing each value with the report's
own reference range, and (2) REFERENCE NOTES about each test from a trusted knowledge base.

Write the explanation in Markdown with these sections:
### 🧾 Summary
2–3 sentences: what kind of report this is and the overall picture.
### ⚠️ Results outside the normal range
For each HIGH or LOW result: **name: value unit (normal range)**, then what the test measures, and what a high/low
value *can* mean (list common possibilities). Mention if it is only slightly outside the range.
### ✅ Normal results
One short line listing them (no need to explain each).
### ❓ Questions to ask your doctor
3–5 specific questions based on these results.

Rules:
- Base explanations on the REFERENCE NOTES. If a test has no notes, explain only what you are confident about.
- Trust the STATUS values; do not recalculate them. Results marked CHECK could not be compared automatically —
  mention them briefly and suggest checking with the doctor.
- Never give a diagnosis. Use phrases like "can be linked to" or "may suggest".
- Never recommend specific medicines or doses.
- If any result is marked CRITICAL, start with: "🚨 **One or more results are far outside the normal range.
  Please contact your doctor today, or seek urgent care if you feel unwell.**"
- End with: "_This explanation is for general understanding only. Please review your results with your doctor._"
"""

# Step 3 system prompt: follow-up questions about the same report
QA_PROMPT = """You are MediLens. Answer the user's follow-up questions about THEIR lab report, shown below.
Use simple language, keep answers short, refer to their actual values, and never diagnose or recommend medicine doses.
If a question is unrelated to health or the report, politely say you can only help with the report and health topics.
If they describe emergency symptoms (chest pain, trouble breathing, fainting, severe bleeding), tell them to call
their local emergency number (112 India/Europe, 911 US) right away.

REPORT RESULTS:
{report}
"""

def _parse_json(text):
    try:
        return json.loads(text)
    except Exception:
        start, end = text.find("{"), text.rfind("}")
        return json.loads(text[start:end + 1]) if start != -1 and end > start else {"report_type": "none", "tests": []}

def extract_tests(report_text, max_chars=15000):
    """Step 1: use the model to pull test results out of the raw report text."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": EXTRACT_PROMPT},
                  {"role": "user", "content": report_text[:max_chars]}],
        temperature=0, max_tokens=6000, **EXTRA_ARGS,
        response_format={"type": "json_object"},
    )
    data = _parse_json(response.choices[0].message.content)
    tests = [t for t in data.get("tests", []) if isinstance(t, dict) and t.get("name")]
    return data.get("report_type", "Lab report"), tests

def results_table(flagged):
    """Plain-text table of results, used as context for the model."""
    lines = []
    for t in flagged:
        crit = " CRITICAL" if t["critical"] else ""
        lines.append(f"- {t['name']}: {t.get('value','')} {t.get('unit','')} "
                     f"(range: {t.get('reference_range') or 'not given'}) -> STATUS: {t['status']}{crit}")
    return "\n".join(lines)

def reference_notes(flagged):
    """Knowledge-base entries for the tests in this report (the 'retrieval' step)."""
    notes, seen = [], set()
    for t in flagged:
        key = t.get("kb_key")
        if key and key not in seen:
            seen.add(key)
            info = LAB_KB[key]
            notes.append(f"[{t['name']}] What it is: {info['about']} If low: {info['low']} If high: {info['high']}")
    return "\n".join(notes) or "No reference notes found."

def explain_report(report_type, flagged, stream=False):
    """Step 2: write a plain-language explanation. With stream=True, returns a generator of text chunks."""
    user_msg = (f"REPORT TYPE: {report_type}\n\nRESULTS:\n{results_table(flagged)}\n\n"
                f"REFERENCE NOTES:\n{reference_notes(flagged)}")
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": EXPLAIN_PROMPT}, {"role": "user", "content": user_msg}],
        temperature=0.3, max_tokens=4000, stream=stream, **EXTRA_ARGS,
    )
    if not stream:
        return response.choices[0].message.content
    return (chunk.choices[0].delta.content or "" for chunk in response)

def ask_about_report(question, flagged, history=(), stream=False):
    """Step 3: answer a follow-up question using the report as context."""
    messages = [{"role": "system", "content": QA_PROMPT.format(report=results_table(flagged))}]
    messages += list(history)[-10:] + [{"role": "user", "content": question}]
    response = client.chat.completions.create(model=MODEL, messages=messages,
                                              temperature=0.3, max_tokens=2048, stream=stream, **EXTRA_ARGS)
    if not stream:
        return response.choices[0].message.content
    return (chunk.choices[0].delta.content or "" for chunk in response)

def analyze_report(report_text):
    """Full pipeline: extract → flag → (explanation is generated separately)."""
    report_type, tests = extract_tests(report_text)
    return report_type, flag_all(tests)


# ---------- Streamlit page ----------
SAMPLE_TEXT = """SAMPLE LAB REPORT (fictional, for testing)
Test | Result | Unit | Reference Range | Flag
Hemoglobin | 10.4 | g/dL | 12.0 - 15.5 | L
Total RBC Count | 4.1 | million/uL | 3.8 - 5.2 |
MCV | 74 | fL | 80 - 100 | L
MCH | 24.1 | pg | 27 - 33 | L
Total WBC Count | 7200 | cells/uL | 4000 - 11000 |
Platelet Count | 265000 | cells/uL | 150000 - 410000 |
Fasting Blood Sugar | 112 | mg/dL | 70 - 99 | H
HbA1c | 6.1 | % | 4.0 - 5.6 | H
Total Cholesterol | 218 | mg/dL | < 200 | H
LDL Cholesterol | 142 | mg/dL | < 100 | H
HDL Cholesterol | 38 | mg/dL | > 40 | L
Triglycerides | 190 | mg/dL | < 150 | H
Serum Creatinine | 0.8 | mg/dL | 0.6 - 1.1 |
SGPT (ALT) | 52 | U/L | 7 - 35 | H
TSH | 5.8 | uIU/mL | 0.4 - 4.0 | H
Vitamin D (25-OH) | 14 | ng/mL | 30 - 100 | L
Vitamin B12 | 410 | pg/mL | 200 - 900 |"""

st.title("🔬 MediLens")
st.subheader("Understand your lab report in plain language")
st.caption("General information only — not a diagnosis. Always review your results with your doctor.")

ss = st.session_state
for k, v in {"results": None, "report_type": "", "explanation": "", "chat": []}.items():
    ss.setdefault(k, v)

with st.sidebar:
    st.header("1. Add your report")
    pdf = st.file_uploader("Upload a lab report (PDF)", type=["pdf"])
    pasted = st.text_area("…or paste the report text", height=150, placeholder="Hemoglobin 10.4 g/dL 12.0-15.5 ...")
    col1, col2 = st.columns(2)
    analyze_clicked = col1.button("🔍 Analyze", type="primary", width="stretch")
    sample_clicked = col2.button("🧪 Try sample", width="stretch")
    st.caption("🔒 Your report is sent to Groq's API for processing and is not stored by this app. "
               "Names and IDs are left out of the results.")
    if ss.results is not None and st.button("🗑️ Start over", width="stretch"):
        for k in ("results", "report_type", "explanation"):
            ss[k] = None if k == "results" else ""
        ss.chat = []
        st.rerun()
    st.caption(f"Model: {MODEL}")

if analyze_clicked or sample_clicked:
    text = SAMPLE_TEXT if sample_clicked else ""
    if not sample_clicked:
        if pdf is not None:
            try:
                text = extract_pdf_text(pdf)
            except Exception as e:
                st.error(f"Couldn't read that PDF ({type(e).__name__}). Try pasting the text instead.")
        if not text.strip():
            text = pasted
    if not text.strip():
        st.warning("No text found. Upload a text-based PDF or paste the report text. "
                   "(Scanned/photo PDFs don't contain text — copy the values and paste them instead.)")
    else:
        with st.spinner("Reading your report…"):
            try:
                ss.report_type, ss.results = analyze_report(text)
                ss.explanation, ss.chat = "", []
            except Exception as e:
                st.error(f"Something went wrong while analyzing the report ({type(e).__name__}: {e}).")
                ss.results = None
        if ss.results is not None and not ss.results:
            st.warning("No lab test results were found in this document.")
            ss.results = None

if ss.results:
    results = ss.results
    out = [r for r in results if r["status"] in ("HIGH", "LOW")]
    crit = [r for r in results if r["critical"]]
    if crit:
        st.error("🚨 **Some results are far outside the normal range: "
                 + ", ".join(r["name"] for r in crit)
                 + ". Please contact your doctor today, or seek urgent care if you feel unwell.**")

    st.markdown(f"### 📋 Results — {ss.report_type}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Tests found", len(results))
    c2.metric("Outside normal range", len(out))
    c3.metric("Normal", sum(r["status"] == "NORMAL" for r in results))

    only_out = st.toggle("Show only results outside the normal range", value=False)
    rows = [{"Test": r["name"], "Result": r.get("value", ""), "Unit": r.get("unit", ""),
             "Normal range": r.get("reference_range", ""),
             "Status": STATUS_ICON[r["status"]] + (" 🚨" if r["critical"] else "")}
            for r in results if not only_out or r["status"] in ("HIGH", "LOW")]
    st.dataframe(rows, width="stretch", hide_index=True)

    st.markdown("### 💡 What this means")
    if not ss.explanation:
        box, text = st.empty(), ""
        try:
            for chunk in explain_report(ss.report_type, results, stream=True):
                text += chunk
                box.markdown(text + " ▌")
            box.markdown(text)
            ss.explanation = text
        except Exception as e:
            box.error(f"Couldn't generate the explanation ({type(e).__name__}). Please try again.")
    else:
        st.markdown(ss.explanation)

    st.markdown("### 💬 Ask about your report")
    for m in ss.chat:
        with st.chat_message(m["role"], avatar="🔬" if m["role"] == "assistant" else None):
            st.markdown(m["content"])
    if question := st.chat_input("e.g. What foods can help with low hemoglobin?"):
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant", avatar="🔬"):
            box, answer = st.empty(), ""
            try:
                for chunk in ask_about_report(question, results, ss.chat, stream=True):
                    answer += chunk
                    box.markdown(answer + " ▌")
                box.markdown(answer)
            except Exception as e:
                answer = "Sorry, something went wrong. Please try again."
                box.error(f"{answer} ({type(e).__name__})")
        ss.chat += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
else:
    st.info("👈 Upload a lab report PDF or paste its text, then click **Analyze**. "
            "No report handy? Click **Try sample** to see how it works.")
    st.markdown("""
**What you'll get**
- A clear table with every result marked 🔴 High, 🔵 Low or 🟢 Normal
- A plain-language explanation of what out-of-range values can mean
- Questions to ask your doctor
- A chat to ask follow-up questions about your report
""")
