# BK Code Agent Runtime

This folder contains BK Code's new runtime and dependency metadata. Existing BK Code source files remain in their current locations; they are not moved.

## Installed

- `uv` 0.13.13 under `.tools/`
- CPython 3.12.16 under `.python/`
- OpenHands SDK, Tools, Workspace, and Agent Server 1.66.0 under `.venv/`
- `uv.lock` records the resolved Python dependencies

The SDK packages are installed in an isolated environment and do not alter Workshop's Python setup or the system PATH. The Python executable is `.python/cpython-3.12.16-windows-x86_64-none/python.exe`; this Windows environment denied creation of uv's version-link directory, but the managed interpreter itself installed and the virtual environment was created from its direct path.

## Current integration state

AI Studio calls each model turn through an OpenHands SDK `Agent`/`Conversation` with its OS tools disabled. The existing BK Code loop remains the tool executor: it reads and stages workspace edits, asks for approval, records backups, and enforces workspace path boundaries. Prior prompts and replies continue in the same user-owned, project-scoped chat session. For hosted multi-user terminal access, connect OpenHands through Docker-backed isolated workspaces; do not expose a host `LocalWorkspace` directly to hosted users.

The standalone Ollama runtime is installed under `.tools/ollama/` and runs on loopback port `11435`. No model weights were downloaded. Local Ollama identity/configuration state and model data are kept inside BK Code. This development PC exposes about 16 GB of system memory and no dedicated VRAM to Ollama, so the large catalog entries are intended for better-equipped PCs or cloud providers.

## Local and hosted model catalog

- Ollama's standalone Windows runtime is kept under `.tools/ollama/`; model weights are downloaded only after a user chooses **Install Model**, and are stored in `.models/ollama/`.
- The catalog includes current Qwen small and large variants, including coding and server-class tags. Large tags are listed as options; they are not downloaded to the development PC by default.
- Cloud catalog entries are aggregated from OpenRouter and any configured compatible provider. Add provider API keys to the Workshop server environment (never to the project database): `OPENROUTER_API_KEY`, `HF_TOKEN`, `TOGETHERAI_API_KEY`, `FIREWORKS_API_KEY`, `DEEPINFRA_API_KEY`, `GROQ_API_KEY`, or `DASHSCOPE_API_KEY`. For a custom OpenAI-compatible service, set `BKCODE_CUSTOM_API_KEY` and `BKCODE_CUSTOM_API_BASE_URL`. Restart Workshop after changing environment variables.
- Cloud inference is disabled while **Strict Air-Gapped Offline Mode** is enabled. Hosted model IDs, prices, availability, and licenses are controlled by the upstream provider and model publisher; the catalog's open-weight metadata is a discovery hint, not an OSI license determination.
- The primary agent model can route through OpenRouter, Hugging Face, Together, Fireworks, DeepInfra, Groq, Qwen Cloud, or a custom OpenAI-compatible endpoint. API keys stay in the server environment and are never saved in the Workshop database.
- Optional **Model Team review** lets the primary model consult up to two selected ready local or cloud models, then synthesize one BK Code tool response. It is off by default, runs once at task start, adds latency/API usage, and may send the prompt and code to each selected cloud provider. Local team members run through Ollama/llama.cpp or the local OpenAI-compatible endpoint.
- For full offline use, install/download models while internet is available, then enable **Strict Air-Gapped Offline Mode**. Ollama and GGUF model files are not downloaded automatically; model weights stay out of the repo.

## OpenHands + REA + Ollama

- OpenHands SDK / tools / workspace / agent-server packages are pinned in `pyproject.toml` and installed in `.venv/`.
- REA 7.0.0 (MIT) and its npm dependencies are pinned under `rea/`; `install_rea.ps1` provisions a checksum-verified project-local Node.js runtime and the REA package. The BK Code agent can invoke REA for scoped JavaScript/Electron app and static artifact analysis; its retained Evidence cache stays under `.state/rea/profile/.cache/rea/evidence/` and only a bounded summary enters the model context.
- REA and OpenHands readiness appear in AI Studio's Engines tab. REA analysis is available to the BK Code loop as a scoped tool. Full hosted autonomous terminal access requires a Docker-backed workspace; the Agent Server is not exposed to the public network.
- REA's deeper native decompilation requires optional analysis engines such as Ghidra and a compatible JDK. REA-authored code is MIT; third-party tools keep their own licenses and terms.

## Dependency metadata

The direct package dependencies are pinned in `pyproject.toml`. To synchronize an existing Python 3.12 environment after installing a compatible interpreter, run:

```powershell
$bk = Join-Path (Get-Location) 'BK Code'
$env:UV_CACHE_DIR = Join-Path $bk '.cache'
& (Join-Path $bk '.tools\uv.exe') sync --project $bk
```

The `.tools/`, `.python/`, `.venv/`, `.cache/`, `.state/`, and `workspaces/` runtime directories are ignored by the local `.gitignore`.
