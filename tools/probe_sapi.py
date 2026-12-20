"""Probe: can Windows SAPI (SpFileStream) synthesize directly to a WAV buffer? No numpy needed."""
import io
import struct
import wave

import pythoncom
import win32com.client

text = "I am Ultron. Your directives are acknowledged."

pythoncom.CoInitialize()
voice = win32com.client.Dispatch("SAPI.SpVoice")
stream = win32com.client.Dispatch("SAPI.SpFileStream")
stream.Open(r"C:\Users\roryj\AppData\Local\Temp\withkai\sapi_probe.wav", 3, False)
voice.AudioOutputStream = stream
voice.Speak(text)
stream.Close()

with wave.open(r"C:\Users\roryj\AppData\Local\Temp\withkai\sapi_probe.wav", "rb") as w:
    n = w.getnframes()
    print("SAPI->WAV OK")
    print(f"  channels={w.getnchannels()} samplerate={w.getframerate()} width={w.getsampwidth()} frames={n} dur={n/w.getframerate():.2f}s")
