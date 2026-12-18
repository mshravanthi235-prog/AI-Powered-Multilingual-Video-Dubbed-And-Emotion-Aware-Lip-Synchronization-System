from pathlib import Path

from backend.speech_to_text import transcribe_audio
from backend.translation import translate_text
from backend.emotion import detect_emotion
from backend.text_to_speech import generate_speech
from backend.lip_sync import synchronize_lips


def process_video(input_video, output_dir, target_language, progress_callback=None):
    """
    Process a video through the complete AI dubbing pipeline.

    progress_callback, when provided, receives:
        progress_callback(stage_key, status, message)

    Status values:
        in_progress
        completed
    """

    def report(stage_key, status, message):
        if progress_callback:
            try:
                progress_callback(stage_key, status, message)
            except Exception as exc:
                # A progress-reporting problem should not stop video processing.
                print(f"Progress reporting error: {exc}")

    input_video = Path(input_video)
    output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    # Stage 1: Speech-to-text
    report(
        "transcription",
        "in_progress",
        "Transcribing the original video audio..."
    )

    transcript, source_language = transcribe_audio(str(input_video))

    report(
        "transcription",
        "completed",
        "Speech transcription completed."
    )

    # Stage 2: Translation
    report(
        "translation",
        "in_progress",
        f"Translating the transcript into {target_language}..."
    )

    translated_text = translate_text(
        transcript,
        target_language,
        source_language
    )

    report(
        "translation",
        "completed",
        "Translation completed."
    )

    # Stage 3: Emotion detection
    report(
        "emotion",
        "in_progress",
        "Analysing the emotion in the original transcript..."
    )

    emotion = detect_emotion(transcript)

    report(
        "emotion",
        "completed",
        f"Emotion detection completed: {emotion}."
    )

    # Stage 4: Emotion-aware speech generation
    generated_audio = output_dir / "dubbed_audio.mp3"

    report(
        "speech",
        "in_progress",
        "Generating emotion-aware dubbed speech..."
    )

    generate_speech(
        translated_text,
        target_language,
        emotion,
        str(generated_audio)
    )

    report(
        "speech",
        "completed",
        "Dubbed speech generation completed."
    )

    # Stage 5: Lip synchronization
    report(
        "lip_sync",
        "in_progress",
        "Synchronizing the speaker's lip movements with the dubbed audio..."
    )

    final_video = synchronize_lips(
        str(input_video),
        str(generated_audio),
        str(output_dir)
    )

    report(
        "lip_sync",
        "completed",
        "Lip synchronization completed."
    )

    # Stage 6: Final output verification
    report(
        "final_video",
        "in_progress",
        "Verifying the final output video..."
    )

    final_video_path = Path(final_video)

    if not final_video_path.is_file():
        raise FileNotFoundError(
            f"The final output video was not found: {final_video_path}"
        )

    report(
        "final_video",
        "completed",
        "The final dubbed video was saved successfully."
    )

    return {
        "source_language": source_language,
        "transcript": transcript,
        "translated_text": translated_text,
        "emotion": emotion,
        "generated_audio": str(generated_audio),
        "output_video": str(final_video_path)
    }
