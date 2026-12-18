import asyncio
import edge_tts


VOICE_MAP = {
    "English": "en-IN-NeerjaNeural",
    "Hindi": "hi-IN-SwaraNeural",
    "Kannada": "kn-IN-SapnaNeural",
    "Telugu": "te-IN-ShrutiNeural",
    "Tamil": "ta-IN-PallaviNeural",
    "Malayalam": "ml-IN-SobhanaNeural",
    "Bengali": "bn-IN-TanishaaNeural",
    "Marathi": "mr-IN-AarohiNeural"
}


EMOTION_RATE = {
    "joy": "+10%",
    "sadness": "-10%",
    "anger": "+15%",
    "fear": "-5%",
    "surprise": "+10%",
    "disgust": "-5%",
    "neutral": "+0%"
}


def generate_speech(text, target_language, emotion, output_path):
    """
    Convert translated text into speech.
    Voice and speaking rate are adjusted based on emotion.
    """

    voice = VOICE_MAP.get(
        target_language,
        "en-IN-NeerjaNeural"
    )

    rate = EMOTION_RATE.get(
        emotion,
        "+0%"
    )

    async def create_audio():
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=rate
        )

        await communicate.save(output_path)

    asyncio.run(create_audio())

    return output_path
