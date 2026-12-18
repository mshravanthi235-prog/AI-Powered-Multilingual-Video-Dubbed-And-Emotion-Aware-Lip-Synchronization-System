from transformers import pipeline


# Load an emotion detection model
emotion_model = pipeline(
    "text-classification",
    model="j-hartmann/emotion-english-distilroberta-base",
    top_k=1
)


def detect_emotion(text):
    """
    Detect the main emotion expressed in the text.
    """

    if not text or not text.strip():
        return "neutral"

    result = emotion_model(text)

    emotion = result[0][0]["label"]

    return emotion
