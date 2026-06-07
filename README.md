# RoboMunch Backend Server

FastAPI backend server for the RoboMunch mobile app.

## Features

- Text chat endpoint using `HuggingFaceTB/SmolLM2-360M-Instruct`
- Speech-to-text endpoint using `openai/whisper-tiny`
- Text-to-image endpoint using `stable-diffusion-v1-5/stable-diffusion-v1-5`
- Static web test page at `/`

## Endpoints

```text
POST /api/chat
POST /api/stt
POST /api/paint
```

## Requirements

Install `ffmpeg` for speech-to-text audio loading on Windows:

```powershell
winget install Gyan.FFmpeg
```

Restart PowerShell, then verify:

```powershell
ffmpeg -version
```

## Run Without Docker

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open locally:

```text
http://localhost:8000
```

For Android emulator clients, use this backend URL inside the Flutter app:

```text
http://10.0.2.2:8000
```

For a real Android phone, use your computer's LAN IP:

```text
http://192.168.1.x:8000
```

## Run With Docker

```powershell
docker compose up --build
```

The Flutter mobile app lives in a separate repository:

```text
https://github.com/canerylmz/RoboMunch-Flutter-App
```
