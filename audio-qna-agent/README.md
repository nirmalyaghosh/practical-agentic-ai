# Audio Q&A Agent

Audio attribution pipeline: diarization, speaker identification, and Q&A with confidence propagation.

## Pipeline

Four stages:

1. **Audio Extraction** - downloads best audio stream from YouTube via `yt-dlp`
2. **Diarization + Transcription** - `WhisperX` produces speaker-segmented transcript with word-level alignment
3. **Speaker Identification Agent** - LLM agent resolves anonymous labels (SPEAKER_00) to named individuals
4. **Q&A Agent** - answers questions with per-answer speaker attribution and confidence propagation

## Setup

```bash
uv venv .venv
uv pip install -e "."
```

Copy the env template and fill in your keys:

```bash
cp audio-qna-agent.env.example audio-qna-agent.env
```

Required environment variables:

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | API key for the LLM (speaker identification + Q&A agents) |
| `HF_TOKEN` | Hugging Face token for pyannote's gated diarization model |
| `MODEL_NAME` | LLM model name (default: `gpt-4o-mini`) |
| `OUTPUT_DIR` | Directory for downloaded audio and outputs (default: `output`) |
| `FFMPEG_DIR` | Path to ffmpeg `bin` directory (added to process PATH at startup) |

### Dependencies

- **ffmpeg** is required. `WhisperX` uses it internally to decode audio into raw PCM. Audio extraction via `yt-dlp` does not need ffmpeg (downloads best stream as-is without conversion).

  **Windows (via winget):**
  ```bash
  winget install --id Gyan.FFmpeg -e
  ```
  After installation, winget places the binary under a long path like:
  ```
  C:\Users\<you>\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_...\ffmpeg-8.0.1-full_build\bin
  ```
  Rather than modifying your system PATH, set the `FFMPEG_DIR` variable in your `.env` file to point to that `bin` directory. The application adds it to the process PATH at startup.

  **macOS:**
  ```bash
  brew install ffmpeg
  ```
- **Hugging Face token** is needed because `pyannote/speaker-diarization-3.1` is a gated model. Accept the license at [hf.co/pyannote/speaker-diarization-3.1](https://hf.co/pyannote/speaker-diarization-3.1), then generate a read token at [hf.co/settings/tokens](https://hf.co/settings/tokens).

## Usage

Create a clips config JSON (see `clips/` for examples):

```json
{
    "clips": [
        {
            "name": "clip-name",
            "url": "https://www.youtube.com/watch?v=...",
            "min_speakers": 2,
            "max_speakers": 3,
            "questions": [
                "Who said X?",
                "What did Y say about Z?"
            ],
            "ground_truth": "clips/clip-name/ground_truth.json"
        }
    ]
}
```

Run:

```bash
python -m audio_qna_agent clips/clip-name/clips_config.json
```

## Evaluation

The pipeline evaluates against manually created ground truth:

- **SIA (Speaker Identification Accuracy)**: fraction of speakers correctly identified
- **Q&A Attribution Accuracy**: fraction of answers attributed to the correct speaker
