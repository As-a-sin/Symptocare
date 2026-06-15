from pathlib import Path
import os
import pickle

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
load_dotenv(BASE_DIR / ".env")

# Initialize Flask app
app = Flask(__name__)
cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]
if not cors_origins:
    cors_origins = ["*"]

CORS(app, resources={r"/*": {"origins": cors_origins}}, supports_credentials=True)
app.config["CORS_HEADERS"] = "Content-Type"


def _load_model(model_path: Path):
    if not model_path.exists():
        raise FileNotFoundError(f"Missing model file: {model_path}")
    with model_path.open("rb") as model_file:
        return pickle.load(model_file)


outcome_model = _load_model(ASSETS_DIR / "outcome_model.pkl")
disease_model = _load_model(ASSETS_DIR / "disease_model.pkl")


def _normalize_provider(provider: str) -> str:
    value = (provider or "openai").lower()
    if value == "chatgpt":
        return "openai"
    return value


def _get_openai_reply(messages):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not configured in server/.env.")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The 'openai' package is not installed. Run pip install -r server/requirements.txt.") from exc

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": "You are a helpful and supportive medical assistant."},
            *messages,
        ],
    )
    return response.choices[0].message.content


def _get_gemini_reply(messages):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured in server/.env.")

    try:
        import google.generativeai as genai
    except ImportError as exc:
        raise RuntimeError(
            "The 'google-generativeai' package is not installed. Run pip install -r server/requirements.txt."
        ) from exc

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
        system_instruction="You are a helpful and supportive medical assistant.",
    )

    history = []
    for message in messages[:-1]:
        role = "user" if message.get("role") == "user" else "model"
        history.append({"role": role, "parts": [message.get("content", "")]})

    chat = model.start_chat(history=history)
    user_input = messages[-1].get("content", "")
    response = chat.send_message(user_input)
    return response.text


# Welcome GET Request API
@app.route("/", methods=["GET"])
def status():
    return jsonify({"service": "diagnoze-api", "status": "active"}), 200


@app.route("/predict", methods=["POST"])
def predict():
    data = request.get_json(silent=True) or {}
    required_fields = [
        "fever",
        "cough",
        "fatigue",
        "difficulty_breathing",
        "age",
        "gender",
        "blood_pressure",
        "cholesterol",
    ]
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return jsonify({"error": f"Missing required fields: {', '.join(missing_fields)}"}), 400

    input_data = pd.DataFrame(
        {
            "Fever": [data["fever"]],
            "Cough": [data["cough"]],
            "Fatigue": [data["fatigue"]],
            "Difficulty Breathing": [data["difficulty_breathing"]],
            "Age": [data["age"]],
            "Gender": [data["gender"]],
            "Blood Pressure": [data["blood_pressure"]],
            "Cholesterol Level": [data["cholesterol"]],
        }
    )
    outcome_prediction = outcome_model.predict(input_data)[0]

    if outcome_prediction != "Positive":
        return jsonify({"status": False, "disease": None}), 200

    disease_prediction = disease_model.predict(input_data)[0]
    return jsonify({"status": True, "disease": disease_prediction}), 200


@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(silent=True) or {}
        messages = data.get("messages", [])
        if not isinstance(messages, list) or not messages:
            return jsonify({"error": "messages must be a non-empty array."}), 400

        provider = _normalize_provider(data.get("provider", "openai"))
        if provider == "openai":
            reply = _get_openai_reply(messages)
        elif provider == "gemini":
            reply = _get_gemini_reply(messages)
        else:
            return jsonify({"error": "Invalid provider specified. Use 'openai' or 'gemini'."}), 400

        return jsonify({"reply": reply}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
