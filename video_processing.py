"""
Main video-processing pipeline.

This file is intentionally separated into modules so each AI stage
can be implemented/tested independently.
"""

from pathlib import Path

from backend.speech_to_text import transcribe_audio
from backend.translation import translate_text
from backend.emotion import detect_emotion
from backend.text_to_speech import generate_speech
from backend.lip_sync import synchronize_lips

def process_video(input_video, output_dir, target_language):
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)

    # Stage 1: Speech-to-text
    transcript = transcribe_audio(input_video)

    # Stage 2: Translation
    translated_text = translate_text(transcript, target_language)

    # Stage 3: Emotion analysis
    emotion = detect_emotion(transcript)

    # Stage 4: Emotion-aware text-to-speech
    generated_audio = generate_speech(
        translated_text,
        target_language,
        emotion,
        output_dir
    )

    # Stage 5: Lip synchronization
    final_video = synchronize_lips(
        input_video,
        generated_audio,
        output_dir
    )

    return {
        "transcript": transcript,
        "translated_text": translated_text,
        "emotion": emotion,
        "generated_audio": generated_audio,
        "output_video": final_video
    }
