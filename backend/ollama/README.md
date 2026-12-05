# GRAM-SETU local AI (Ollama)

This gives the AI chat a real local LLM response (no cloud key) using Ollama's OpenAI-compatible API.

## Fast setup (recommended)
1. Install Ollama: https://ollama.com
2. Pull a base model and create the GRAM-SETU model:
   ```bash
   ollama pull llama3.1:8b
   ollama create gramsetu -f backend/ollama/Modelfile
   ollama serve
   ```
3. Configure backend (`backend/.env`):
   ```env
   ANTHROPIC_API_KEY=
   LLM_API_KEY=ollama
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_MODEL=gramsetu
   ```
   (Any non-empty `LLM_API_KEY` is accepted by the local adapter; Ollama ignores it.)
4. Start backend and test:
   ```bash
   cd backend && source .venv/bin/activate
   uvicorn app.main:app --reload --port 8000
   ```

The backend sends the GRAM-SETU system knowledge plus the user's live context (profile/market/loan/subscription) with every request.

## Optional: real fine-tuning
Ollama `create` does prompt/parameter customization, not weight training. For real training:
1. Prepare JSONL chat data (see `training-sample.jsonl`).
2. Fine-tune a base model with Unsloth/axolotl (LoRA/QLoRA).
3. Export GGUF (e.g. `q4_k_m`).
4. Update `Modelfile` to `FROM ./gramsetu-finetuned-q4_k_m.gguf` and run `ollama create gramsetu -f backend/ollama/Modelfile`.
