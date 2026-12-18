model = None

def transcribe_audio(video_path):
    global model

    import whisper

    if model is None:
        model = whisper.load_model("tiny", device="cpu")

    result = model.transcribe(video_path)

    text = result["text"].strip()
    language = result.get("language", "unknown")

    return text, language
