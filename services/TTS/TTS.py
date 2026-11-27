# =============================================================================================
# Usage:
# - synthesize          : Convert text file to speech and save as audio file
# - synthesize_text     : Convert a raw text string to speech and save as audio file
# - list_voices         : List available voices, optionally filtered by locale/gender
# - test_voice          : Quick test of a voice with a short phrase
# - set_voice           : Change the active voice at runtime
# =============================================================================================

import os
import sys
sys.path.append(f"{os.path.dirname(os.path.abspath(__file__))}/../..")

import asyncio
from pathlib import Path
from typing import Optional

import edge_tts

from services.Base import ServiceBase
from utils.output_message_format.output_colour import (
    print_error, print_success, print_warning, print_info
)


# Default voice – British English, natural-sounding female
DEFAULT_VOICE = "en-GB-SoniaNeural"

# Default output format
DEFAULT_OUTPUT_FORMAT = "mp3"


class TTS(ServiceBase):
    """
    Text-to-Speech service built on top of Microsoft Edge TTS (edge-tts).

    Converts a plain-text script file (or a raw string) into an audio file.
    Voice, rate, volume, and pitch can all be tweaked at construction time or
    swapped at runtime via :meth:`set_voice`.

    Args:
        voice (str): Edge TTS voice name.  Defaults to ``en-GB-SoniaNeural``.
        rate (str): Speech rate offset, e.g. ``"+0%"``, ``"-10%"``, ``"+20%"``.
        volume (str): Volume offset, e.g. ``"+0%"``, ``"-20%"``.
        pitch (str): Pitch offset, e.g. ``"+0Hz"``, ``"-50Hz"``.
        output_dir (str): Directory where generated audio files are saved.
            Created automatically if it does not exist.
    """

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        rate: str = "+0%",
        volume: str = "+0%",
        pitch: str = "+0Hz",
        output_dir: str = "tts_output",
    ) -> None:
        super().__init__()
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.pitch = pitch
        self.output_dir = output_dir

        os.makedirs(self.output_dir, exist_ok=True)
        print_info(f"Voice      : {self.voice}")
        print_info(f"Rate       : {self.rate}  |  Volume: {self.volume}  |  Pitch: {self.pitch}")
        print_info(f"Output dir : {os.path.abspath(self.output_dir)}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_voice(self, voice: str) -> None:
        """
        Change the active voice at runtime.

        Args:
            voice (str): New Edge TTS voice name (e.g. ``"en-US-JennyNeural"``).
        """
        self.voice = voice
        print_info(f"Voice changed to: {self.voice}")

    def synthesize(
        self,
        script_path: str,
        output_filename: Optional[str] = None,
        subtitle_path: Optional[str] = None,
    ) -> str:
        """
        Read a plain-text script file and synthesize it to audio.

        Args:
            script_path (str): Path to the ``.txt`` file containing the script.
            output_filename (str, optional): Name of the output audio file
                (including extension, e.g. ``"my_audio.mp3"``).  When omitted
                the input filename stem is reused with the default format.
            subtitle_path (str, optional): Path to save a WebVTT subtitle
                (``.vtt``) file alongside the audio.  Omit to skip subtitles.

        Returns:
            str: Absolute path to the generated audio file.

        Raises:
            FileNotFoundError: If ``script_path`` does not exist.
            RuntimeError: If synthesis fails.
        """
        script_path = Path(script_path)
        if not script_path.exists():
            print_error(f"Script file not found: {script_path}")
            raise FileNotFoundError(f"Script file not found: {script_path}")

        text = script_path.read_text(encoding="utf-8").strip()
        if not text:
            print_warning("Script file is empty – nothing to synthesize.")
            return ""

        if output_filename is None:
            output_filename = f"{script_path.stem}.{DEFAULT_OUTPUT_FORMAT}"

        output_path = os.path.join(self.output_dir, output_filename)
        print_info(f"Synthesizing script: {script_path.name}  →  {output_filename}")

        return self._run_synthesis(text, output_path, subtitle_path)

    def synthesize_text(
        self,
        text: str,
        output_filename: str = f"output.{DEFAULT_OUTPUT_FORMAT}",
        subtitle_path: Optional[str] = None,
    ) -> str:
        """
        Synthesize a raw text string directly to audio.

        Args:
            text (str): The text to convert to speech.
            output_filename (str): Name of the output audio file.
            subtitle_path (str, optional): Path to save a WebVTT subtitle file.

        Returns:
            str: Absolute path to the generated audio file.

        Raises:
            ValueError: If ``text`` is empty.
            RuntimeError: If synthesis fails.
        """
        if not text or not text.strip():
            print_error("Cannot synthesize empty text.")
            raise ValueError("Text must not be empty.")

        output_path = os.path.join(self.output_dir, output_filename)
        print_info(f"Synthesizing text ({len(text)} chars)  →  {output_filename}")

        return self._run_synthesis(text.strip(), output_path, subtitle_path)

    def test_voice(
        self,
        voice: Optional[str] = None,
        phrase: str = "Hello! This is a test of the text-to-speech service.",
        output_filename: str = "voice_test.mp3",
    ) -> str:
        """
        Quick sanity-check: synthesize a short phrase and save it.

        Args:
            voice (str, optional): Voice to test.  Defaults to the current
                :attr:`voice`.
            phrase (str): The phrase to speak.
            output_filename (str): Output audio filename.

        Returns:
            str: Absolute path to the generated test audio file.
        """
        original_voice = self.voice
        if voice:
            self.set_voice(voice)

        print_info(f"Running voice test for: {self.voice}")
        try:
            result = self.synthesize_text(phrase, output_filename)
            print_success(f"Voice test completed successfully: {result}")
            return result
        finally:
            # Restore original voice if a temporary one was used
            if voice and voice != original_voice:
                self.set_voice(original_voice)

    def list_voices(
        self,
        locale: Optional[str] = None,
        gender: Optional[str] = None,
    ) -> list[dict]:
        """
        Retrieve available Edge TTS voices, with optional filtering.

        Args:
            locale (str, optional): Filter by locale prefix, e.g. ``"en-GB"``,
                ``"en-US"``, ``"fr-FR"``.  Case-insensitive.
            gender (str, optional): Filter by gender: ``"Male"`` or ``"Female"``.
                Case-insensitive.

        Returns:
            list[dict]: Each dict contains ``Name``, ``ShortName``, ``Gender``,
                ``Locale``, and ``SuggestedCodec`` keys.
        """
        voices = asyncio.run(edge_tts.list_voices())

        if locale:
            voices = [v for v in voices if v["Locale"].lower().startswith(locale.lower())]
        if gender:
            voices = [v for v in voices if v["Gender"].lower() == gender.lower()]

        print_info(f"Found {len(voices)} voice(s)" +
                   (f" matching locale='{locale}'" if locale else "") +
                   (f" gender='{gender}'" if gender else ""))
        for v in voices:
            print(f"  {v['ShortName']:40s}  {v['Gender']:8s}  {v['Locale']}")

        return voices

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run_synthesis(
        self,
        text: str,
        output_path: str,
        subtitle_path: Optional[str] = None,
    ) -> str:
        """
        Core async synthesis routine wrapped for synchronous use.

        Args:
            text (str): Text to synthesize (pre-validated, non-empty).
            output_path (str): Full path of the output audio file.
            subtitle_path (str, optional): Full path for the WebVTT subtitle file.

        Returns:
            str: Absolute path to the saved audio file.

        Raises:
            RuntimeError: If edge-tts reports an error.
        """
        try:
            asyncio.run(self._async_synthesize(text, output_path, subtitle_path))
        except Exception as e:
            print_error(f"Synthesis failed: {str(e)}")
            raise RuntimeError(f"TTS synthesis failed: {str(e)}") from e

        abs_path = os.path.abspath(output_path)
        size_kb = os.path.getsize(abs_path) / 1024
        print_success(f"Audio saved  →  {abs_path}  ({size_kb:.1f} KB)")
        return abs_path

    async def _async_synthesize(
        self,
        text: str,
        output_path: str,
        subtitle_path: Optional[str] = None,
    ) -> None:
        """
        Actual async edge-tts call.

        Args:
            text (str): Text to convert.
            output_path (str): Where the audio is written.
            subtitle_path (str, optional): Where the subtitle (``.vtt``) is written.
        """
        communicate = edge_tts.Communicate(
            text,
            voice=self.voice,
            rate=self.rate,
            volume=self.volume,
            pitch=self.pitch,
        )

        if subtitle_path:
            sub_maker = edge_tts.SubMaker()
            with open(output_path, "wb") as audio_file:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_file.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        sub_maker.feed(chunk)
            with open(subtitle_path, "w", encoding="utf-8") as vtt_file:
                vtt_file.write(sub_maker.get_srt())
            print_success(f"Subtitles saved  →  {os.path.abspath(subtitle_path)}")
        else:
            await communicate.save(output_path)

    # ------------------------------------------------------------------
    # ServiceBase interface
    # ------------------------------------------------------------------

    def cleanup(self) -> None:
        """
        Cleanup – nothing persistent to release for TTS, but required by
        :class:`~services.Base.ServiceBase`.
        """
        print_success("TTS cleanup completed.")

    # ------------------------------------------------------------------
    # Convenience: callable interface
    # ------------------------------------------------------------------

    def __call__(
        self,
        script_path: str,
        output_filename: Optional[str] = None,
        subtitle_path: Optional[str] = None,
    ) -> str:
        """
        Calling the service instance directly is a shorthand for
        :meth:`synthesize`.

        Example::

            tts = TTS()
            tts("scripts/my_script.txt")
        """
        return self.synthesize(script_path, output_filename, subtitle_path)
