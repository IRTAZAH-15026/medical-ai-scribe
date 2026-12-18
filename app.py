import streamlit as st
import json
import os
import re
from dotenv import load_dotenv
from groq import Groq
from faster_whisper import WhisperModel
from fpdf import FPDF
from datetime import datetime

# 1. Load the API key silently from the .env file
load_dotenv()
groq_key = os.getenv("GROQ_API_KEY")

# 2. Force the Medical Look & Hide the Sidebar
st.set_page_config(page_title="Privacy-First AI Scribe", layout="wide", page_icon="🩺")

st.markdown("""
    <style>
    section[data-testid="stSidebar"] { display: none; }
    .stApp { background-color: #ffffff; color: #333333; }
    h1 { color: #005f73; font-family: 'Helvetica Neue', sans-serif; font-weight: bold; }
    .stButton>button { background-color: #0a9396 !important; color: white !important; border-radius: 5px; font-weight: bold; }
    </style>
""", unsafe_allow_html=True)

# 3. Add the Title and Intro
st.title("🩺 Privacy-First AI Medical Scribe")
st.markdown("Upload a consultation audio file or record live. Transcription runs **locally**; entity extraction and report drafting send transcript text to the Groq cloud API. Demo only — use synthetic or consented audio, not real patient data.")
st.divider()

# 4. Audio Input (Quick Load, Upload, or Record)
st.subheader("🎙️ Patient Consultation Input")

st.markdown("**⚡ Quick Load Demo Cases (For Presentation)**")
demo_files = {
    "Case 1: General (Fever & Nausea)": "test_cases/case1_general_fever.mp3",
    "Case 2: Cardiology (Chest Pain)": "test_cases/case2_cardiology_chest_pain.mp3",
    "Case 3: Neurology (Migraine)": "test_cases/case3_neurology_migraine.mp3",
    "Case 4: Orthopedics (Back Pain)": "test_cases/case4_orthopedics_back_pain.mp3",
    "Case 5: Allergy (Rash)": "test_cases/case5_pediatrics_allergy.mp3"
}

selected_demo = st.selectbox("Select a pre-recorded scenario:", ["None"] + list(demo_files.keys()))

demo_audio_file = None
if selected_demo != "None" and os.path.exists(demo_files[selected_demo]):
    with open(demo_files[selected_demo], "rb") as f:
        demo_audio_file = f.read()
    st.success(f"Loaded: {selected_demo}")

st.divider()
st.markdown("**Or use your own audio:**")
col1, col2 = st.columns(2)

with col1:
    uploaded_file = st.file_uploader("Upload .wav or .mp3", type=["wav", "mp3"], key="upload")

with col2:
    recorded_file = st.audio_input("Record a conversation", key="record")

# Determine which input to use (Priority: Demo > Upload > Record)
if demo_audio_file is not None:
    audio_file = demo_audio_file
elif uploaded_file is not None:
    audio_file = uploaded_file
    st.success("File uploaded successfully!")
elif recorded_file is not None:
    audio_file = recorded_file
    st.success("Recording captured successfully!")
else:
    audio_file = None

# 5. Processing Logic
if audio_file is not None:
    with open("temp_audio.wav", "wb") as f:
        if isinstance(audio_file, bytes):
            f.write(audio_file)
        else:
            f.write(audio_file.getbuffer())
    
    st.audio("temp_audio.wav", format="audio/wav")

    if 'playback_start' not in st.session_state:
        st.session_state.playback_start = 0

    if st.button("🚀 Generate Medical Reports", type="primary"):
        with st.status("Step 1: Transcribing audio locally...", expanded=True) as status:
            model = WhisperModel("base", device="cpu", compute_type="int8")
            segments, info = model.transcribe("temp_audio.wav", language="en", beam_size=5, vad_filter=False)
            
            transcript_text = []
            full_text = ""
            for segment in segments:
                transcript_text.append({"start": segment.start, "end": segment.end, "text": segment.text.strip()})
                full_text += segment.text.strip() + " "
            
            st.session_state['transcript_text'] = transcript_text
            st.session_state['full_text'] = full_text
            status.update(label="✅ Step 1: Transcription Complete!", state="complete", expanded=False)
            
        with st.status("Step 2: AI Medical Extraction & ICD-10 Coding...", expanded=True) as status:
            extraction_prompt = f"""
            You are an expert medical coder. Analyze this transcript and extract:
            1. Symptoms (list of strings)
            2. Duration (string)
            3. Measurements (list of strings)
            4. Suggested ICD-10 Codes (list of 1-2 codes with descriptions, e.g., "R50.9: Fever, unspecified")
            Transcript: "{full_text}"
            Return ONLY a valid JSON object with keys: "symptoms", "duration", "measurements", "icd10_codes".
            """
            try:
                client = Groq(api_key=groq_key)
                extract_response = client.chat.completions.create(
                    model="openai/gpt-oss-120b", 
                    messages=[{"role": "user", "content": extraction_prompt}],
                    temperature=0.0,
                    response_format={"type": "json_object"}
                )
                extracted_data = json.loads(extract_response.choices[0].message.content)
                entities = {
                    "symptoms": extracted_data.get("symptoms", []),
                    "duration": extracted_data.get("duration", "Not specified"),
                    "measurements": extracted_data.get("measurements", []),
                    "icd10_codes": extracted_data.get("icd10_codes", [])
                }
                st.session_state['entities'] = entities
                status.update(label=f"✅ Step 2: Extracted {len(entities['symptoms'])} symptoms and {len(entities['icd10_codes'])} ICD-10 codes!", state="complete", expanded=False)
            except Exception as e:
                st.error(f"Extraction failed: {e}")
                entities = {"symptoms": [], "duration": "Unknown", "measurements": [], "icd10_codes": []}
                status.update(label="❌ Step 2: Extraction Failed", state="error", expanded=False)

        with st.status("Step 3: Building Knowledge Graph...", expanded=True) as status:
            graph = {"nodes": [{"id": "Patient_01", "type": "Person", "label": "Patient"}], "edges": []}
            for symptom in entities["symptoms"]:
                graph["nodes"].append({"id": f"Symptom_{symptom}", "type": "Symptom", "label": symptom})
                graph["edges"].append({"from": "Patient_01", "to": f"Symptom_{symptom}", "relationship": "HAS_SYMPTOM"})
            
            if entities["duration"] and entities["duration"] != "Not specified":
                graph["nodes"].append({"id": "Duration", "type": "Time", "label": entities["duration"]})
                if entities["symptoms"]:
                    graph["edges"].append({"from": f"Symptom_{entities['symptoms'][0]}", "to": "Duration", "relationship": "LASTS_FOR"})
            
            for m in entities["measurements"]:
                if ":" in str(m):
                    s_name, val = str(m).split(": ", 1)
                    graph["nodes"].append({"id": f"Val_{val}", "type": "Measurement", "label": val})
                    graph["edges"].append({"from": f"Symptom_{s_name.strip()}", "to": f"Val_{val}", "relationship": "HAS_VALUE"})
            
            for code_info in entities["icd10_codes"]:
                graph["nodes"].append({"id": f"Code_{code_info}", "type": "ICD10", "label": code_info})
                if entities["symptoms"]:
                    graph["edges"].append({"from": f"Symptom_{entities['symptoms'][0]}", "to": f"Code_{code_info}", "relationship": "JUSTIFIES_CODE"})
            
            graph_text = "PATIENT CONTEXT:\n" + "\n".join([f"- {n['type']}: {n['label']}" for n in graph["nodes"]])
            graph_text += "\n\nRELATIONSHIPS:\n" + "\n".join([f"- {e['from']} -> {e['to']} via {e['relationship']}" for e in graph["edges"]])
            st.session_state['graph_text'] = graph_text
            status.update(label="✅ Step 3: Knowledge Graph Built!", state="complete", expanded=False)

        with st.status("Step 4: Generating AI Reports...", expanded=True) as status:
            client = Groq(api_key=groq_key)
            prompts = {
                "SOAP Note": "You are an expert medical scribe. Based ONLY on the provided Patient Context and Relationships, generate a professional SOAP note. Do not hallucinate.",
                "Prior Authorization": "You are a medical billing specialist. Draft a formal 'Letter of Medical Necessity' to an insurance company. You MUST explicitly mention the suggested ICD-10 codes provided in the data. Be persuasive.",
                "Patient Summary": "You are a compassionate healthcare provider. Write a simple, 5th-grade reading level summary for the patient based ONLY on the provided data. Do NOT mention ICD-10 codes."
            }
            reports = {}
            for r_type, prompt in prompts.items():
                response = client.chat.completions.create(
                    model="openai/gpt-oss-120b", 
                    messages=[{"role": "user", "content": f"{prompt}\n\nData:\n{graph_text}"}], 
                    temperature=0.1
                )
                reports[r_type] = response.choices[0].message.content
            
            st.session_state['reports'] = reports
            status.update(label="✅ Step 4: All Reports Generated!", state="complete", expanded=False)

# ==========================================
# DISPLAY SECTION
# ==========================================
if 'reports' in st.session_state:
    reports = st.session_state['reports']
    transcript_text = st.session_state.get('transcript_text', [])
    entities = st.session_state.get('entities', {})
    
    st.divider()
    st.subheader("📄 Final Reports")
    tab1, tab2, tab3 = st.tabs(["SOAP Note", "Prior Authorization", "Patient Summary"])
    with tab1: st.text_area("Clinical Note", reports["SOAP Note"], height=300)
    with tab2: st.text_area("Insurance Letter", reports["Prior Authorization"], height=300)
    with tab3: st.text_area("Patient Handout", reports["Patient Summary"], height=300)

    st.divider()
    st.subheader("🔍 Verification: Click-to-Source Transcript")
    st.info("Click the '▶ Play' button next to any sentence to jump the audio to that exact moment.")
    st.audio("temp_audio.wav", format="audio/wav", start_time=st.session_state.playback_start)
    st.markdown("---")
    
    for i, seg in enumerate(transcript_text):
        col_time, col_text, col_btn = st.columns([1, 6, 1])
        with col_time: st.caption(f"{seg['start']:.1f}s")
        with col_text: st.markdown(f"**[Speaker]**: {seg['text']}")
        with col_btn:
            if st.button("▶ Play", key=f"play_{i}"):
                st.session_state.playback_start = seg['start']
                st.rerun()

    # EHR & PDF Export
    st.divider()
    st.subheader("💾 Export Reports")
    
    def generate_fhir_bundle(entities_data):
        bundle = {"resourceType": "Bundle", "type": "collection", "id": "medical-scribe-encounter-001", "entry": []}
        bundle["entry"].append({"resource": {"resourceType": "Patient", "id": "patient-001", "name": [{"use": "official", "family": "Demo", "given": ["Synthetic"]}]}})
        
        symptoms = entities_data.get("symptoms", [])
        codes = entities_data.get("icd10_codes", [])
        
        for i, symptom in enumerate(symptoms):
            # Never invent a code: only use an LLM-suggested code if present,
            # otherwise export the symptom as uncoded text for clinician review.
            icd_code, icd_display = None, None
            if i < len(codes) and ":" in str(codes[i]):
                parts = str(codes[i]).split(":", 1)
                icd_code, icd_display = parts[0].strip(), parts[1].strip()
            
            bundle["entry"].append({
                "resource": {
                    "resourceType": "Condition",
                    "id": f"condition-{i}",
                    "clinicalStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]},
                    "code": ({"coding": [{"system": "http://hl7.org/fhir/sid/icd-10", "code": icd_code, "display": icd_display}], "text": symptom} if icd_code else {"text": symptom}),
                    "subject": {"reference": "Patient/patient-001"}
                }
            })
        return json.dumps(bundle, indent=2)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**🏥 FHIR-shaped JSON (demo)**")
        st.caption("Downloads demo JSON shaped like HL7 FHIR. Not validated and not connected to any EHR.")
        fhir_json = generate_fhir_bundle(entities)
        st.download_button(label="📥 Download FHIR-shaped JSON (demo)", data=fhir_json, file_name=f"FHIR_Encounter_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", mime="application/json", type="secondary")
        
    with col2:
        st.markdown("**📄 Human-Readable Reports**")
        st.caption("Exports SOAP Note, Prior Auth, and Patient Summary as a formatted PDF.")
        def create_medical_pdf(reports_data):
            import io
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", style='B', size=16)
            pdf.cell(200, 10, txt="AI Medical Scribe Report", ln=True, align='C')
            pdf.set_font("Arial", size=10)
            pdf.cell(200, 10, txt=f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=True, align='C')
            pdf.ln(10)
            for title, content in reports_data.items():
                pdf.set_font("Arial", style='B', size=14)
                pdf.set_fill_color(200, 220, 255)
                pdf.cell(200, 8, txt=title, ln=True, fill=True)
                pdf.ln(2)
                pdf.set_font("Arial", size=11)
                pdf.multi_cell(0, 6, txt=content.encode('ascii', 'ignore').decode('ascii'))
                pdf.ln(5)
            
            # Fix: Use BytesIO buffer to get proper bytes output
            buffer = io.BytesIO()
            pdf.output(buffer)
            return buffer.getvalue()

# ==========================================
# PROFESSIONAL FOOTER & DISCLAIMER
# ==========================================
st.markdown("---")
st.markdown(
    """
    <div style="text-align: center; color: #888888; font-size: 12px; padding: 20px;">
        <p><strong>🔒 Privacy Notice:</strong> Audio transcription runs locally on this device using Faster-Whisper; the audio file is not uploaded. Entity extraction and report drafting send transcript text to the Groq cloud API. This is a student demo — use synthetic or consented audio only, never real patient data. All output must be reviewed and corrected by a licensed healthcare professional.</p>
        <p>© 2024 Privacy-First AI Medical Scribe. Built for secure clinical workflows.</p>
    </div>
    """, 
    unsafe_allow_html=True
)