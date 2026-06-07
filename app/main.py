import base64
import io
import os
import tempfile
import warnings

import torch
from diffusers import DPMSolverMultistepScheduler
from diffusers import StableDiffusionPipeline
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline


warnings.filterwarnings(
    "ignore",
    message="The input name `inputs` is deprecated.*",
    category=FutureWarning,
)

BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")

CHAT_MODEL_ID = os.getenv("CHAT_MODEL_ID", "HuggingFaceTB/SmolLM2-360M-Instruct")
IMAGE_MODEL_ID = os.getenv("IMAGE_MODEL_ID", "stable-diffusion-v1-5/stable-diffusion-v1-5")
STT_MODEL_ID = os.getenv("STT_MODEL_ID", "openai/whisper-tiny")
IMAGE_QUALITY_SUFFIX = (
    "high quality, detailed, sharp focus, coherent composition, vivid colors, polished digital art"
)
IMAGE_NEGATIVE_PROMPT = (
    "low quality, blurry, pixelated, distorted, deformed, bad anatomy, extra limbs, "
    "text, watermark, logo, cropped, poorly drawn"
)
IMAGE_WIDTH = 512
IMAGE_HEIGHT = 232

app = FastAPI(title="RoboMunch")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

image_pipe = None
speech_pipe = None
chat_tokenizer = None
chat_model = None


class TextRequest(BaseModel):
    text: str


def get_image_pipe():
    global image_pipe
    if image_pipe is not None:
        return image_pipe

    device = "cuda" if torch.cuda.is_available() else "cpu"

    image_pipe = StableDiffusionPipeline.from_pretrained(
        IMAGE_MODEL_ID,
        torch_dtype=torch.float32,
        safety_checker=None,
    )
    image_pipe.scheduler = DPMSolverMultistepScheduler.from_config(image_pipe.scheduler.config)
    image_pipe = image_pipe.to(device)
    image_pipe.enable_attention_slicing()
    return image_pipe


def get_speech_pipe():
    global speech_pipe
    if speech_pipe is not None:
        return speech_pipe

    device = 0 if torch.cuda.is_available() else -1
    speech_pipe = pipeline(
        "automatic-speech-recognition",
        model=STT_MODEL_ID,
        device=device,
    )
    speech_pipe.model.generation_config.forced_decoder_ids = None
    return speech_pipe


def get_chat_model():
    global chat_tokenizer, chat_model
    if chat_model is not None:
        return chat_tokenizer, chat_model

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    chat_tokenizer = AutoTokenizer.from_pretrained(CHAT_MODEL_ID)
    chat_model = AutoModelForCausalLM.from_pretrained(CHAT_MODEL_ID, torch_dtype=dtype)
    chat_model = chat_model.to(device)
    chat_model.eval()
    return chat_tokenizer, chat_model


def generate_chat_reply(user_text):
    tokenizer, model = get_chat_model()
    messages = [
        {
            "role": "system",
            "content": (
                "You are RoboMunch, a friendly artist chatbot. Reply as RoboMunch. "
                "Reply briefly and creatively. "
                "If the user asks for an image idea, give one clear prompt under 20 words."
            ),
        },
        {"role": "user", "content": user_text},
    ]

    input_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(input_text, return_tensors="pt").to(model.device)

    with torch.no_grad():
        output = model.generate(
            **inputs,
            max_new_tokens=80,
            do_sample=True,
            temperature=0.7,
            top_p=0.9,
            pad_token_id=tokenizer.eos_token_id,
        )

    new_tokens = output[0][inputs["input_ids"].shape[-1] :]
    return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.post("/api/chat")
def chat(request: TextRequest):
    user_text = request.text.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    try:
        answer = generate_chat_reply(user_text)
    except Exception:
        answer = "I can sketch that idea: a colorful dream scene with bold light and playful details."

    return {"reply": answer}


@app.post("/api/paint")
def paint(request: TextRequest):
    prompt = request.text.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")

    pipe = get_image_pipe()
    enhanced_prompt = f"{prompt}, {IMAGE_QUALITY_SUFFIX}"
    image = pipe(
        enhanced_prompt,
        negative_prompt=IMAGE_NEGATIVE_PROMPT,
        num_inference_steps=32,
        guidance_scale=7.5,
        height=IMAGE_HEIGHT,
        width=IMAGE_WIDTH,
    ).images[0]

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return {"image": f"data:image/png;base64,{encoded}"}


@app.post("/api/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    suffix = os.path.splitext(audio.filename or "recording.webm")[1] or ".webm"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
        temp_file.write(await audio.read())
        temp_path = temp_file.name

    try:
        result = get_speech_pipe()(
            temp_path,
            generate_kwargs={"language": "english", "task": "transcribe"},
        )
        return {"text": result.get("text", "").strip()}
    finally:
        os.remove(temp_path)
