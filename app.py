import streamlit as st
import openai
import requests
from bs4 import BeautifulSoup
import random
from pathlib import Path
import speech_recognition as sr
import tempfile
import sounddevice as sd
import wavio
import os

# ---------------------
# CONFIG
# ---------------------
openai.api_key = os.getenv("OPENAI_API_KEY")  # Get key from Streamlit secrets

COST_PRICES = {
    "2018 toyota camry alternator": 160,
    "2019 honda civic brake pads": 45,
    "2020 ford f-150 radiator": 220,
    "2021 hyundai elantra battery": 110
}

# ---------------------
# FUNCTIONS
# ---------------------

def get_price_from_carparts(query):
    search_url = f"https://www.carparts.com/search?q={query.replace(' ', '+')}"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(search_url, headers=headers, timeout=10)
    soup = BeautifulSoup(r.text, 'html.parser')
    price_tag = soup.find("span", {"class": "actual-price"})
    if price_tag:
        try:
            return float(price_tag.text.strip().replace("$", ""))
        except:
            return None
    return None

def get_cost_price(query, selling_price):
    query_lower = query.lower().strip()
    if query_lower in COST_PRICES:
        return COST_PRICES[query_lower]
    return round(selling_price * random.uniform(0.6, 0.8), 2)

def calculate_gp(selling_price, cost_price):
    gp = selling_price - cost_price
    gp_percent = (gp / selling_price) * 100
    return gp, gp_percent

def speak_response(text):
    audio_file_path = "response.mp3"
    with openai.audio.speech.with_streaming_response.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=text
    ) as response:
        response.stream_to_file(audio_file_path)
    return audio_file_path

def record_and_transcribe(duration=5):
    st.info("🎤 Recording... Please speak now")
    fs = 44100
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='int16')
    sd.wait()
    temp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    wavio.write(temp_wav.name, recording, fs, sampwidth=2)
    
    recognizer = sr.Recognizer()
    with sr.AudioFile(temp_wav.name) as source:
        audio_data = recognizer.record(source)
        try:
            text = recognizer.recognize_google(audio_data)
            return text
        except sr.UnknownValueError:
            return None

# ---------------------
# STREAMLIT UI
# ---------------------

st.set_page_config(page_title="Car Parts Price Bot Demo", page_icon="🚗")
st.title("🚗 AI Car Parts Price Bot (Voice Demo - Low Cost)")

st.markdown("""
Click **Record Voice** to speak your part request,  
or type it manually.  
The bot will fetch a live price from CarParts.com,  
calculate GP from a fake cost database, and speak the result.  
*(Only cheap TTS calls → almost free testing)*
""")

col1, col2 = st.columns(2)
with col1:
    if st.button("🎤 Record Voice"):
        spoken_text = record_and_transcribe()
        if spoken_text:
            st.success(f"You said: {spoken_text}")
            st.session_state["part_query"] = spoken_text
        else:
            st.error("Could not understand your speech. Try again.")

with col2:
    st.session_state["part_query"] = st.text_input("Or type part name:")

if st.button("Get Price"):
    if not st.session_state.get("part_query"):
        st.warning("Please speak or type a part name.")
    else:
        query = st.session_state["part_query"]
        with st.spinner("Searching..."):
            selling_price = get_price_from_carparts(query)
            if selling_price:
                cost_price = get_cost_price(query, selling_price)
                gp, gp_percent = calculate_gp(selling_price, cost_price)
                result_text = (
                    f"The {query} is ${selling_price:.2f}. "
                    f"That’s a gross profit of ${gp:.2f}, which is {gp_percent:.1f}%."
                )

                st.success(result_text)

                audio_path = speak_response(result_text)
                audio_bytes = Path(audio_path).read_bytes()
                st.audio(audio_bytes, format="audio/mp3")
            else:
                st.error("Sorry, could not find a price for that part.")
