# An AI Virtual Mouse and Keyboard

A Windows webcam-based hand gesture controller using MediaPipe, OpenCV and PyAutoGUI, with a Tkinter desktop launcher and virtual keyboard.

## Setup
Use Windows, Python 3.11, a webcam and internet access for the first model download.

```sh
python -m pip install -r requirements.txt
python app.py
```

Alternatively, run `python launcher.py` if uv is installed at `%USERPROFILE%\.local\bin\uv.exe`.

## Controls
- Index finger: cursor movement
- Thumb and index pinch: left click
- Thumb and middle pinch: right click
- V sign: scrolling
- Point and pinch: virtual keyboard selection
- K: toggle keyboard; T: test cursor; Q: quit (camera window focused)

The hand landmark model is downloaded automatically when missing. Move the physical mouse to the top-left corner to trigger PyAutoGUI's emergency stop.
