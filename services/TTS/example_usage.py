"""
TTS Service – example usage
============================

Run from the repo root:
    python services/TTS/example_usage.py

Requires the 'synk' conda environment with edge-tts==7.3.1 installed.
"""

import os, sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)) + "/../..")

from services.TTS.TTS import TTS


# ---------------------------------------------------------------------------
# 1. Basic: synthesize a script file
# ---------------------------------------------------------------------------
def example_synthesize_file():
    tts = TTS(output_dir="tts_output")

    # Create a quick demo script if one doesn't already exist
    script = "tts_output/demo_script.txt"
    os.makedirs("tts_output", exist_ok=True)
    if not os.path.exists(script):
        with open(script, "w") as f:
            f.write(
                "Welcome to SYNKRASIS. This is a demonstration of the text-to-speech service. "
                "The default voice is Sonia, a British English neural voice."
            )

    audio_path = tts.synthesize(script)
    print(f"\nGenerated: {audio_path}\n")
    tts.cleanup()


# ---------------------------------------------------------------------------
# 2. Synthesize raw text with a different voice and produce subtitles
# ---------------------------------------------------------------------------
def example_synthesize_text_with_subs():
    tts = TTS(
        voice="en-US-JennyNeural",
        rate="-5%",
        output_dir="tts_output",
    )

    audio_path = tts.synthesize_text(
        text="Hello from the United States. Subtitles are being generated alongside this audio.",
        output_filename="jenny_with_subs.mp3",
        subtitle_path="tts_output/jenny_with_subs.vtt",
    )
    print(f"\nGenerated: {audio_path}\n")
    tts.cleanup()


# ---------------------------------------------------------------------------
# 3. Quick voice test (default voice)
# ---------------------------------------------------------------------------
def example_test_voice():
    tts = TTS()
    tts.test_voice()
    tts.cleanup()


# ---------------------------------------------------------------------------
# 4. List all British-English voices
# ---------------------------------------------------------------------------
def example_list_voices():
    tts = TTS()
    voices = tts.list_voices(locale="en-GB")
    tts.cleanup()
    return voices


# ---------------------------------------------------------------------------
# 5. Callable shorthand  (instance used as a function)
# ---------------------------------------------------------------------------
def example_callable():
    tts = TTS(voice="en-GB-RyanNeural")

    script = "tts_output/callable_demo.txt"
    os.makedirs("tts_output", exist_ok=True)
    with open(script, "w") as f:
        f.write("This is the callable shorthand. The voice is Ryan, a British male voice.")

    audio_path = tts(script, output_filename="ryan_callable.mp3")
    print(f"\nGenerated: {audio_path}\n")
    tts.cleanup()


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("Example 1 – Synthesize a .txt script file")
    print("=" * 60)
    example_synthesize_file()

    print("=" * 60)
    print("Example 3 – Quick voice test")
    print("=" * 60)
    example_test_voice()

    print("=" * 60)
    print("Example 4 – List en-GB voices")
    print("=" * 60)
    example_list_voices()
