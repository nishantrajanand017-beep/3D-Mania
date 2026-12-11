<div align="center">

# 🧊 3D Mania

**Chat with an AI, drop in a picture, get a 3D model.**

A ChatGPT-style web app that turns images into `.glb` 3D models on your own GPU,<br>
using ComfyUI workflows (Hunyuan3D, Pixal3D, TRELLIS2) and a free LLM that understands what you want.

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![ComfyUI](https://img.shields.io/badge/ComfyUI-3D%20workflows-6b4bb8)
![MongoDB](https://img.shields.io/badge/MongoDB-history-47A248?logo=mongodb&logoColor=white)
![JavaScript](https://img.shields.io/badge/Vanilla-JS-F7DF1E?logo=javascript&logoColor=black)

<img src="docs/media/demo.gif" alt="3D Mania demo: attach an image, watch the progress while snake plays, get a rotating 3D model" width="820">

<sub>▶ Full-quality video: <a href="docs/media/demo.mp4">docs/media/demo.mp4</a> · the waiting part is sped up 8×</sub>

</div>

---

## ✨ Features

- 💬 **ChatGPT-style chat**: one full-screen window with a sidebar of past chats. Attach images with ＋, drag-and-drop or paste.
- 🧠 **An AI that turns your words into settings**: *"make it low poly for a mobile game"* becomes `{"model": "standard", "face_count": 20000}`.
  It works with **OpenAI, Gemini, NVIDIA Nemotron, Grok or OpenRouter** (all have free tiers) and falls back automatically when one is busy.
- 🧊 **3 generation models** to pick from, or let the AI choose:

  | Model | Pipeline | Input | Output |
  |---|---|---|---|
  | **Fast** | Hunyuan3D v2 | 1 image | Untextured mesh, quickest |
  | **Standard** | Pixal3D + TRELLIS2 | 1 image | Textured game-ready mesh |
  | **High detail** | Pixal3D multi-view | Turnaround sheet (front, left, back, right) | Best quality textured mesh |

- 🎨 **No image? Just describe it**: the AI draws one with OpenAI (`gpt-image-2`) in the right layout for the model
  (single centered object, or a 4-view turnaround sheet for High). **You approve it first**: ✅ Use this, 🔄 Regenerate
  or ✏️ Change something. Nothing goes to 3D until you approve.
- 🔍 **Self-checking agent**: before showing a drawing, the AI looks at it (vision) and checks it against the
  rules for the chosen 3D model (one object, nothing cut off, plain background, 4 correct views for High).
  If it fails, it redraws with a fix, up to `SELF_CHECK_RETRIES` times, and shows you what it checked.
- 👋 **First-launch page**: two animated steps (your name, then optional GitHub). Change both later in Settings.
- 🧭 **Model per chat**: Fast by default (the model badge glows softly until you've looked); click it to pick
  Standard or High detail for that chat.
- 💬 **Vox asks before it draws**: a short chat about style, colors and key details (max 3 questions, with quick
  answers you can click), so the paid image matches what you pictured. "Just make it" skips the questions.
- ⬆ **Push to GitHub, with your OK**: "push it to my repo" (or the ⬆ button under a model) shows a card with the
  repo, branch, files and commit message. Only ✅ Push sends it: one commit on a new `vox/...` branch plus a pull
  request, never straight to `main`. Vox can only add files under `assets/3d-mania/` in repos you picked.
- 🤖 **Meet Vox**, the agent: one name and personality across the app (`AGENT_NAME` in `llm.py`).
- 🚫 **Guardrails**: nonsense or off-topic messages get a short "didn't catch that" plus clickable suggestions.
  Copyrighted characters (and lookalikes of them), real people or gore get a one-line reason. Vox only offers
  ideas it would actually draw, and never retries a request the image service has already blocked.
- 📊 **Live progress**: big percentage, current ComfyUI step, elapsed time.
- 🐍 **Snake while you wait**: it plays itself on autopilot until you press an arrow key.
- 🔄 **3D viewer in the chat**: rotate, zoom, download the `.glb`, and one-click **Try again** / **Low poly**.
- 🗄️ **History in MongoDB**: reopen any old chat and its 3D models.
- 🛟 **Works without AI too**: no API key means simple mode, where an image is always turned into a model.

## 📸 Screenshots

| Start screen | Attach an image |
|---|---|
| ![Start screen](docs/images/01-home.png) | ![Image attached in the composer](docs/images/03-attach.png) |
| **Generating (with snake)** | **Result: rotating 3D model** |
| ![Progress card with percentage and snake](docs/images/04-progress.png) | ![Finished 3D model in the chat](docs/images/05-result.png) |

## 🛠️ How it works

```mermaid
flowchart LR
    U([You]) -->|text + image| P["Chat page<br/>static/index.html"]
    P -->|POST /api/chat| A["app.py<br/>FastAPI server"]
    A -->|"what does the user want?"| L["llm.py<br/>Gemini / OpenRouter / Nemotron / Grok"]
    L -->|"{action, model, settings, reply}"| A
    A -->|background job| C["comfy.py"]
    C -->|fill workflows/*.json<br/>queue + WebSocket progress| Q[("ComfyUI<br/>your GPU")]
    Q -->|.glb| C
    A <-->|chats + generations| M[("MongoDB")]
    P -->|"GET /api/jobs/id every second"| A
```

1. The page sends your message (and image) to `POST /api/chat`.
2. `llm.py` asks the LLM for a **small JSON decision**: chat or generate, which model, which settings. The LLM never edits the ComfyUI workflow itself.
3. `app.py` validates the settings (`clean_settings`), creates a job and runs it in a **background thread**, one job at a time (a GPU lock, for 8 GB cards).
4. `comfy.py` uploads the image, writes the settings into the right nodes of the workflow template, queues it, and follows ComfyUI's **WebSocket** for live progress.
5. The page polls `GET /api/jobs/<id>` every second. When the job is done, the `.glb` is shown with `<model-viewer>`, and the result is stored in MongoDB.

**Settings the AI can change:** `seed`, `face_count` (1k–2M), `texture_size` (1024/2048/4096), `detail` (1024/1280/1536), `remove_background`.

## 🚀 Getting started

### Requirements
- Windows with an **NVIDIA GPU** (built and tested on an RTX 5060 with 8 GB VRAM and 16 GB RAM)
- [Python 3.12+](https://www.python.org/downloads/), [ComfyUI](https://www.comfy.org/download), [MongoDB Community Server](https://www.mongodb.com/try/download/community) (optional, for history)
- The 3D models in ComfyUI's `models` folder (from the [Comfy-Org pages on Hugging Face](https://huggingface.co/Comfy-Org)):

  | File | Folder | Used by |
  |---|---|---|
  | `hunyuan3d-dit-v2_fp16.safetensors` | `checkpoints` | Fast |
  | `trellis_2_int8_convrot.safetensors` | `diffusion_models` | Standard |
  | `pixal3d_multiview_int8_convrot.safetensors` | `diffusion_models` | High |
  | `trellis_2_shape_vae_bf16`, `trellis_2_texture_vae_bf16` | `vae` | Standard, High |
  | `dino_v3_L_naf_fp32.safetensors` | `clip_vision` | Standard, High |
  | `moge_2_vitl_normal_fp16.safetensors` | `geometry_estimation` | Standard |
  | `birefnet.safetensors` | `background_removal` | Standard, High |

### Install
```powershell
git clone https://github.com/OMTECH070/3D-Mania.git
cd 3D-Mania
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
```
Open `.env` and paste at least one free API key ([Gemini](https://aistudio.google.com/apikey) or [OpenRouter](https://openrouter.ai/keys)).
No key? The app still works in simple mode.

### Run
Double-click **`start.bat`**. It starts ComfyUI in its own window if it isn't running yet, then opens **http://127.0.0.1:7860**.

| Launcher | What it does |
|---|---|
| `start.bat` | ComfyUI (if needed) + 3D Mania with the AI chat |
| `start_no_ai.bat` | Same, with the AI switched off (no API calls) |

> In `start.bat`, set `COMFY_DIR` (top of the file) to where your ComfyUI is installed. `start.bat` first checks
> ports 8188-8191 and 8000, so it never starts a second ComfyUI next to one Comfy Desktop already runs.

## 🐙 Connect GitHub (optional)

Vox signs in with a **GitHub App** and the **device flow**: you type a short code on github.com, so your password
never touches this app and no secret key is stored in it. Do this once:

1. GitHub → **Settings → Developer settings → GitHub Apps → New GitHub App**.
2. **Name**: anything, e.g. `vox-3d-mania-yourname`. **Homepage URL**: `http://127.0.0.1:7860`.
3. Tick **Enable Device Flow**. Untick **Webhook → Active**.
4. **Untick "Expire user authorization tokens"**. Refreshing an expiring token needs a client secret, which a local
   app can't keep safe; with expiry on you'd have to reconnect every 8 hours.
5. **Repository permissions**: *Contents* → Read and write, *Pull requests* → Read and write (*Metadata* stays Read-only).
6. **Where can this app be installed?** → Only on this account. Create the app.
7. Copy the **Client ID** into `.env` as `GITHUB_CLIENT_ID`, and the app's URL name (the last part of
   `github.com/apps/<name>`) as `GITHUB_APP_SLUG`. Restart 3D Mania.
8. In the app: ⚙️ Settings → **Connect GitHub** → enter the code on GitHub → **Choose repos on GitHub** → pick the
   repos Vox may use → ↻ Refresh.

The token is kept in your system's password store (Windows Credential Manager) through `keyring`, never in `.env`,
MongoDB or a file. Your profile (name, 3D experience, what you make, styles, tools, speed-vs-quality priority, a short note)
and GitHub username are in `data/profile.json` (ignored by git), separate from the chat history in MongoDB.

## 👤 Profile

On first launch a 5-step onboarding asks for your name and 3D experience level (the only required fields), then
optional preferences: what you make, favourite styles, where you'll use the models, speed vs quality, and a
free note. Optionally connect GitHub, then confirm. Edit it any time from ⚙️ Settings or your name at the
bottom of the sidebar.

Every time you save, 3D Mania writes a short `preferences` paragraph into `data/profile.json` (about 350
characters, so it costs very few tokens). Vox reads it with every message and uses it as your standing defaults:
how technical to be, which style to assume, which model to lean towards. Whatever you type in chat still wins.
Profiles from older versions are upgraded automatically: email, organization and role are dropped.

## ⚙️ Configuration (`.env`)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDERS` | `openai,gemini,nvidia,grok,openrouter` | Order to try the AI providers (`none` = AI off) |
| `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `NVIDIA_API_KEY`, `GROK_API_KEY` | – | Keys; providers without a key are skipped |
| `OPENAI_API_KEY` | – | Lets the app draw images from text (optional, paid) |
| `OPENAI_IMAGE_MODEL`, `OPENAI_IMAGE_QUALITY` | `gpt-image-2`, `medium` | Image model and quality (`low` / `medium` / `high`) |
| `OPENAI_MODEL` | `gpt-6.1-terra,gpt-6-luna` | Chat models (reasoning off for speed) |
| `GITHUB_CLIENT_ID`, `GITHUB_APP_SLUG` | – | Your GitHub App, for the optional GitHub connection |
| `GITHUB_ASSET_DIR` | `assets/3d-mania` | The only folder Vox may add files to in your repos |
| `SELF_CHECK_RETRIES` | `2` | How many times the agent may redraw an image that fails its own check |
| `GEMINI_MODEL` (etc.) | built-in list | Override the model list, comma-separated |
| `COMFY_URL` | `http://127.0.0.1:8188` | Where ComfyUI listens |
| `COMFY_AUTODETECT` | `1` | If ComfyUI isn't at a local `COMFY_URL`, also look on ports 8188-8191 and 8000 (Comfy Desktop moves to the next free port). `0` turns it off |
| `MONGO_URL`, `MONGO_DB` | `mongodb://127.0.0.1:27017`, `3dmania` | Database |

`.env` is in `.gitignore`. **Never commit your keys.**

## 📁 Project structure

```
3D Mania
├── app.py              FastAPI server: chat API, background jobs, history API
├── comfy.py            ComfyUI client: fill template, run, track progress, download
├── llm.py              LLM "brain": human words → JSON decision, provider fallback
├── imagegen.py         Text → draft image (OpenAI), with 3D-ready prompt templates
├── github.py           GitHub sign-in (device flow), repo list, push to a new branch + pull request
├── userprofile.py      Profile + validation (data/profile.json) + GitHub token in the OS password store
├── db.py               MongoDB: chats + generations collections
├── static/index.html   The whole UI: chat, progress card, 3D viewer, snake
├── workflows/          fast.json · standard.json · high.json (ComfyUI API format)
├── start.bat           One-click launcher (+ start_no_ai.bat)
├── docs/               Screenshots and demo video for this README
├── requirements.txt    Python dependencies (pip install -r requirements.txt)
└── .env.example        Template for your API keys
```

### API

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/status` | ComfyUI / AI / DB status and the model list |
| `POST` | `/api/chat` | Form: `session_id`, `text`, `model`, optional `image`, optional `action` (`approve` / `regenerate` / `retry` + `job_id`) → `{reply, job, draft}` |
| `GET` | `/api/jobs/{id}` | Job progress or result |
| `GET` | `/api/chats` · `/api/chats/{id}` | Chat list / one chat with messages |
| `DELETE` | `/api/chats/{id}` | Delete a chat and its generation records |
| `GET` · `POST` | `/api/profile` | Read / save the profile (`setup_done: true` finishes onboarding; 422 lists field errors) |
| `POST` | `/api/profile/validate` | Check fields without saving (used by each onboarding step) |
| `POST` | `/api/github/device/start` · `/poll` | GitHub sign-in with the device flow |
| `GET` | `/api/github/repos` | Repos the user allowed the app to use |
| `POST` | `/api/github/push` | Approve (or cancel) the push shown on the card |
| `POST` | `/api/github/disconnect` | Forget the GitHub token |

Interactive API docs: **http://127.0.0.1:7860/docs**

## 🩺 Troubleshooting

| Problem | Fix |
|---|---|
| Red **ComfyUI** dot / *"ComfyUI isn't running at …"* | Start ComfyUI (`start.bat`, or Comfy Desktop). Hover the dot for the reason. If its window says another port (e.g. 8189), it is found automatically; set `COMFY_URL` to it to skip the search. Then press **↻ Retry**: the approved image is kept |
| *"ComfyUI rejected the workflow (missing model files?)"* | Download the listed model into the listed folder |
| ComfyUI closes during **Standard/High** | Out of GPU/RAM memory: ask for a smaller texture, fewer faces or detail 1024 |
| *"The free AI chat is busy / out of quota"* (429/503) | Wait a minute or add another provider's key. Images still generate with default settings |
| Yellow **AI chat** dot | No API key: simple mode |
| *"MongoDB offline · chats not saved"* | Start the MongoDB service (`net start MongoDB`) or fix `MONGO_URL`. Until then chats live in memory only; the profile is unaffected |

## 🙏 Built with

[ComfyUI](https://github.com/comfyanonymous/ComfyUI) ·
[Hunyuan3D](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) ·
[TRELLIS](https://github.com/microsoft/TRELLIS) ·
[FastAPI](https://fastapi.tiangolo.com/) ·
[MongoDB](https://www.mongodb.com/) ·
[`<model-viewer>`](https://modelviewer.dev/) ·
[OpenAI-compatible APIs](https://ai.google.dev/gemini-api/docs/openai) from Gemini, OpenRouter, NVIDIA and xAI
