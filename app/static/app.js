const paintForm = document.querySelector("#paintForm");
const promptInput = document.querySelector("#promptInput");
const imageOutput = document.querySelector("#imageOutput");

const chatForm = document.querySelector("#chatForm");
const chatInput = document.querySelector("#chatInput");
const chatOutput = document.querySelector("#chatOutput");
const voiceButton = document.querySelector("#voiceButton");

let recorder = null;
let audioChunks = [];

function autoResizeField(field) {
  field.style.height = "auto";
  field.style.height = `${field.scrollHeight}px`;
}

function bindGrowingTextField(field, form) {
  autoResizeField(field);

  field.addEventListener("input", () => autoResizeField(field));
  field.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
}

function addMessage(name, text) {
  const line = document.createElement("p");
  const label = document.createElement("strong");
  label.textContent = `${name}:`;

  line.appendChild(label);
  line.append(` ${text}`);
  chatOutput.appendChild(line);
  chatOutput.scrollTop = chatOutput.scrollHeight;
}

async function postJson(url, data) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }

  return response.json();
}

paintForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = promptInput.value.trim();
  if (!text) return;

  imageOutput.innerHTML = "<span>Painting...</span>";

  try {
    const data = await postJson("/api/paint", { text });
    imageOutput.innerHTML = `<img src="${data.image}" alt="Generated painting" />`;
  } catch (error) {
    imageOutput.innerHTML = "<span>Image generation failed. Check the server terminal.</span>";
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = chatInput.value.trim();
  if (!text) return;

  addMessage("YOU", text);
  chatInput.value = "";
  autoResizeField(chatInput);

  try {
    const data = await postJson("/api/chat", { text });
    addMessage("RoboMunch", data.reply);
  } catch (error) {
    addMessage("RoboMunch", "My chat model is not ready yet. Please check TGI.");
  }
});

voiceButton.addEventListener("click", async () => {
  if (recorder && recorder.state === "recording") {
    recorder.stop();
    voiceButton.classList.remove("recording");
    return;
  }

  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  recorder = new MediaRecorder(stream);
  audioChunks = [];

  recorder.addEventListener("dataavailable", (event) => {
    audioChunks.push(event.data);
  });

  recorder.addEventListener("stop", async () => {
    const audio = new Blob(audioChunks, { type: "audio/webm" });
    const formData = new FormData();
    formData.append("audio", audio, "voice.webm");

    const response = await fetch("/api/stt", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    chatInput.value = data.text || "";
    autoResizeField(chatInput);
    stream.getTracks().forEach((track) => track.stop());
  });

  recorder.start();
  voiceButton.classList.add("recording");
});

bindGrowingTextField(promptInput, paintForm);
bindGrowingTextField(chatInput, chatForm);
