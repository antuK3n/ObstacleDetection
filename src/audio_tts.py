"""
Audio TTS module for obstacle announcements.
Uses espeak with BlueALSA for Bluetooth audio output.
"""

import subprocess
import threading
import time
import os

# Bluetooth device MAC address
BT_DEVICE = "41:42:0D:40:32:C7"

class AudioTTS:
    """Text-to-speech for obstacle announcements."""

    def __init__(self):
        self.last_announcement = ""
        self.last_time = 0
        self.cooldown = 2.0  # seconds between same announcements
        self.lock = threading.Lock()
        self._bt_available = None
        self._bt_check_time = 0

    def _check_bluetooth(self) -> bool:
        """Check if Bluetooth audio device is available."""
        current_time = time.time()
        # Cache result for 10 seconds
        if self._bt_available is not None and current_time - self._bt_check_time < 10:
            return self._bt_available

        try:
            result = subprocess.run(
                ['bluealsa-aplay', '-l'],
                capture_output=True, text=True, timeout=5
            )
            self._bt_available = BT_DEVICE in result.stdout
            self._bt_check_time = current_time
            return self._bt_available
        except:
            self._bt_available = False
            self._bt_check_time = current_time
            return False

    def speak(self, text: str, force: bool = False):
        """Speak the given text.

        Args:
            text: Text to speak
            force: If True, bypass cooldown
        """
        with self.lock:
            current_time = time.time()

            # Check cooldown
            if not force:
                if text == self.last_announcement:
                    if current_time - self.last_time < self.cooldown:
                        return False

            self.last_announcement = text
            self.last_time = current_time

        # Speak in background thread
        thread = threading.Thread(target=self._speak_worker, args=(text,))
        thread.daemon = True
        thread.start()
        return True

    def _speak_worker(self, text: str):
        """Worker thread for speaking."""
        try:
            if self._check_bluetooth():
                # Use Bluetooth output via bluealsa
                espeak_cmd = ['espeak', '-v', 'en', '-s', '150', '--stdout', text]
                aplay_cmd = ['aplay', '-D', f'bluealsa:DEV={BT_DEVICE},PROFILE=a2dp']

                espeak_proc = subprocess.Popen(espeak_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                aplay_proc = subprocess.Popen(aplay_cmd, stdin=espeak_proc.stdout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                espeak_proc.stdout.close()
                aplay_proc.wait(timeout=10)
            else:
                # Fallback to default audio (3.5mm jack)
                subprocess.run(
                    ['espeak', '-v', 'en', '-s', '150', text],
                    timeout=10,
                    capture_output=True
                )
        except Exception as e:
            print(f"TTS error: {e}")


# Global TTS instance
_tts = None

def get_tts() -> AudioTTS:
    """Get or create the global TTS instance."""
    global _tts
    if _tts is None:
        _tts = AudioTTS()
    return _tts

def speak(text: str, force: bool = False) -> bool:
    """Speak text using the global TTS instance."""
    return get_tts().speak(text, force)

def is_bluetooth_connected() -> bool:
    """Check if Bluetooth audio is available."""
    return get_tts()._check_bluetooth()


if __name__ == '__main__':
    # Test the TTS
    print("Testing TTS...")
    print(f"Bluetooth connected: {is_bluetooth_connected()}")
    speak("Obstacle detection ready", force=True)
    time.sleep(3)
    print("Done")
