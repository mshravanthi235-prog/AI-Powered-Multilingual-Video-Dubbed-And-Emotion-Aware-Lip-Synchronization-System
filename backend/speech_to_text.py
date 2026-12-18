import whisper


# Load Whisper model once when the application starts
model = whisper.load_model("tiny")


def transcribe_audio(video_path):
    """
    Convert the speech in a video into text.
    Whisper automatically detects the spoken language.
    """

    result = model.transcribe(video_path)

    text = result["text"].strip()
    language = result.get("language", "unknown")

    return text, language
