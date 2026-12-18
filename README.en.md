# SuiMic · 随声

[简体中文](README.md) | English

Use your phone as a wireless microphone for Windows. Connect both devices to the same local network and scan a QR code to stream audio from your phone’s browser. No mobile app is required.

## Quick start

1. Install Python 3.12 or later on Windows. Open a terminal in the project folder and run `python -m pip install -r requirements.txt`.
2. Double-click `启动麦克风.cmd` or run `python mic.py`. The desktop dashboard opens at [127.0.0.1:8744](http://127.0.0.1:8744). Select headphones under **声音发送到** (Audio output) to test the sound without feedback.
3. Scan the QR code with your phone. SuiMic generates a temporary self-signed certificate each time it starts. Compare the address and the certificate’s SHA-256 fingerprint with the connection details on the dashboard. If you can’t verify both, stop here.
4. Tap **开始传音** (Start streaming) and allow microphone access. Keep the browser tab in the foreground and the screen unlocked. Speak into the phone and listen through your headphones.

Tap **静音** (Mute) to pause the audio or **断开连接** (Disconnect) to release the microphone. Close the terminal window on your PC to stop the server.

## Use SuiMic in a voice chat app

To route playback into a microphone input, install a virtual audio cable. SuiMic does not include a driver. If you use [VB-CABLE](https://vb-audio.com/Cable/), select these devices.

| Where | Device |
| --- | --- |
| SuiMic dashboard → Audio output | CABLE Input |
| Voice chat app → Microphone | CABLE Output |

Changing the output device disconnects the phone. Tap **开始传音** again, then check the input meter in your voice chat app.

## Latency and troubleshooting

The default playback buffer is 460 ms. On a stable network, try 240 ms to reduce call latency. If you hear gaps, increase the buffer. Restart streaming after changing the setting.

If the phone can’t connect, check that both devices can communicate on the local network and that Windows Firewall allows inbound TCP traffic on port 8743 on your trusted private network. Some mobile browsers restrict microphone access on sites with self-signed certificates.

See the [Chinese user guide](使用说明.txt) for more settings and troubleshooting tips.

## Privacy and network access

SuiMic encrypts the audio stream on your local network and does not save recordings. The desktop dashboard listens only on the PC’s loopback interface on port 8744. The phone connects to TCP port 8743.

Use SuiMic only on a trusted network. Keep both ports private. The QR code and full pairing URL contain a temporary access key, so avoid sharing them or screenshots of the dashboard.
