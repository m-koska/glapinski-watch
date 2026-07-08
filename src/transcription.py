import gc
import os
import warnings
import torch
import whisperx
import whisperx.diarize

# Suppress noisy framework warnings from console output
warnings.filterwarnings("ignore", message=".*degrees of freedom is <= 0.*")
warnings.filterwarnings("ignore", message=".*torchcodec is not installed correctly*")
warnings.filterwarnings("ignore", message=".*libtorchcodec*")
warnings.filterwarnings("ignore", message=".*loaded checkpoint*")
warnings.filterwarnings("ignore", message=".*TensorFloat-32.*")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
INPUT_DIRECTORY = os.path.join(PROJECT_ROOT, "data", "mp3")
OUTPUT_DIRECTORY = os.path.join(PROJECT_ROOT, "data", "transcriptions")

def run_transcription_pipeline():
    # --- CONFIGURATION ---
    HF_TOKEN = ""  # HuggingFace user access token
    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    BATCH_SIZE = 20
    MODEL_SIZE = "large-v3"

    os.makedirs(OUTPUT_DIRECTORY, exist_ok=True)

    # 1. Load models
    # Forcing Polish language to skip automatic language detection and save time
    print("Loading transcription model...")
    model = whisperx.load_model(
        MODEL_SIZE, DEVICE, compute_type="float16", language="pl"
    )

    print("Loading alignment model...")
    model_a, metadata = whisperx.load_align_model(
        language_code="pl", device=DEVICE
    )

    print("Loading speaker diarization model...")
    diarize_model = whisperx.diarize.DiarizationPipeline(
        token=HF_TOKEN, device=DEVICE
    )

    # 2. Load audio files
    files = [f for f in os.listdir(INPUT_DIRECTORY) if f.endswith(".mp3")]

    for i, file in enumerate(files, start=1):
        file_name = os.path.splitext(file)[0]
        txt_path = os.path.join(OUTPUT_DIRECTORY, f"{file_name}.txt")

        # Checkpoint: skip if already transcribed in a previous run
        if os.path.exists(txt_path):
            continue

        print(f"[{i}/{len(files)}] Processing file: {file}")
        audio_path = os.path.join(INPUT_DIRECTORY, file)

        print("> Transcribing text...")
        audio = whisperx.load_audio(audio_path)

        # 2.1 Transcription (forcing Polish language to save time)
        result = model.transcribe(audio, batch_size=BATCH_SIZE, language="pl")

        # 2.2 Forced Alignment
        # Aligns text tokens with exact audio timestamps
        print("> Aligning timestamps...")
        result = whisperx.align(
            result["segments"],
            model_a,
            metadata,
            audio,
            DEVICE,
            return_char_alignments=False,
        )

        # 2.3 Speaker Diarization
        # Groups text segments by speaker IDs using voice features
        print("> Diarizing speakers...")
        diarize_segments = diarize_model(audio)
        result = whisperx.assign_word_speakers(diarize_segments, result)

        # 2.4 Save as text
        # The output format is structured and optimized for further text mining analysis
        with open(txt_path, "w", encoding="utf-8") as f:
            for segment in result["segments"]:
                speaker = segment.get("speaker", "UNKNOWN_SPEAKER")
                text = segment["text"].strip()
                f.write(f"[{speaker}] {text}\n")

        # Explicitly clear GPU memory to prevent CUDA Out of Memory errors
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        print(f"> Saved transcript to: {txt_path}")


if __name__ == "__main__":
    # Optimize GPU settings for performance if CUDA is available
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    run_transcription_pipeline()