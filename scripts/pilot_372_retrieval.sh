#!/usr/bin/env bash
# Synthetic-only smoke test. Requires a pre-provisioned local Ollama model.
set -euo pipefail
binary="$(realpath "${1:?Gleann binary required}")"
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
export HOME="$root/home"
mkdir -p "$HOME/.gleann" "$root/docs"
cat > "$HOME/.gleann/config.json" <<'JSON'
{"embedding_provider":"ollama","embedding_model":"bge-m3","ollama_host":"http://127.0.0.1:11434","llm_provider":"ollama","rerank_enabled":false,"expand":false}
JSON
unset OLLAMA_API_KEY OPENAI_API_KEY ANTHROPIC_API_KEY GEMINI_API_KEY
curl --fail --silent --max-time 5 http://127.0.0.1:11434/api/tags > "$root/models.json"
python3 - "$root/models.json" <<'PY'
import json, sys
models = json.load(open(sys.argv[1]))["models"]
assert any(m["name"] in ("bge-m3", "bge-m3:latest") for m in models), "Local embedding model missing"
PY
printf '%s\n' 'Synthetic source pilot-372-alpha: coastal wetlands reduce storm surge through vegetation and shallow water.' > "$root/docs/pilot-372-alpha.md"
printf '%s\n' 'Synthetic source pilot-372-beta: mechanical clocks measure time through oscillating pendulums.' > "$root/docs/pilot-372-beta.md"
"$binary" index build pilot-372 --docs "$root/docs" > "$root/build.log" 2>&1
"$binary" search pilot-372 'coastal wetlands storm surge vegetation' --top-k 1 > "$root/result.log" 2>&1
grep -qi 'pilot-372-alpha' "$root/result.log"
grep -qi 'storm surge' "$root/result.log"
printf '%s\n' 'Synthetic source-bound retrieval passed'
