import subprocess
from pathlib import Path


def synchronize_lips(input_video, generated_audio, output_dir):
    project_root = Path(__file__).resolve().parent.parent
    wav2lip_dir = project_root / "models" / "Wav2Lip"
    wav2lip_script = wav2lip_dir / "inference.py"
    checkpoint = wav2lip_dir / "checkpoints" / "wav2lip.pth"

    input_video = Path(input_video).resolve()
    generated_audio = Path(generated_audio).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    wav_audio = output_dir / "dubbed_audio.wav"
    ffmpeg_command = [
        "ffmpeg", "-i", str(generated_audio),
        "-ar", "16000", "-ac", "1", "-y", str(wav_audio)
    ]
    subprocess.run(ffmpeg_command, check=True)

    output_video = output_dir / f"{input_video.stem}_dubbed.mp4"

    command = [
        "python", str(wav2lip_script),
        "--checkpoint_path", str(checkpoint),
        "--face", str(input_video),
        "--audio", str(wav_audio),
        "--outfile", str(output_video),
        "--resize_factor", "2",
        "--face_det_batch_size", "32",
    ]

    subprocess.run(command, check=True, cwd=str(wav2lip_dir))
    return str(output_video)

