# AI-Powered Multilingual Video Dubbing and Emotion-Aware Lip Synchronization System

## Project goal

A single web application where a user can:

1. Sign up / log in
2. Upload a video
3. Select a target language
4. Convert speech to text
5. Translate the speech
6. Detect emotion
7. Generate emotion-aware speech
8. Synchronize the speaker's lips with the generated speech
9. Watch/download the final video
10. View processing history

## Technology

- Frontend: HTML, CSS, JavaScript
- Backend: Python + Flask
- Database: SQLite
- Video processing: FFmpeg
- Speech recognition: Whisper (planned)
- Translation: multilingual translation engine (planned)
- Emotion analysis: AI model (planned)
- TTS: multilingual TTS engine (planned)
- Lip synchronization: locally integrated lip-sync model (planned)

## Important architecture rule

The lip-sync stage must be integrated into the Python backend. The user should NOT be redirected to an external lip-sync website.

## Current status

This ZIP is the clean project foundation. Authentication, dashboard, SQLite history, upload flow, result page and module structure are included.

The AI modules contain clear integration points. We will connect and test each AI component one at a time rather than installing everything at once.

## Run

Create and activate a virtual environment, then:

    pip install -r requirements.txt
    python app.py

Open:

    http://127.0.0.1:5000

## Suggested development order

1. Test Sign Up/Login
2. Test Dashboard
3. Test video upload
4. Add FFmpeg
5. Add Whisper
6. Add translation
7. Add emotion detection
8. Add TTS
9. Integrate lip-sync model locally
10. Test complete pipeline
11. Improve UI and prepare viva
