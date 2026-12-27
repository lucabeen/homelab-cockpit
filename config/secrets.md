# Secrets-Inventar (nur Namen, keine Werte) — 27.12.2026
| Secret | Ort (Pfad) | Consumer |
|---|---|---|
| Lumen-Telegram-Bot-Token | /opt/homelab/secrets/lumen_dump_bot_token.txt | homelab-dumppoller |
| Postgres-Credential n8n | n8n-Credential "Postgres Orchestrierung" | n8n-Workflows |
| LiteLLM master key | LiteLLM-Config/Env (homelab-litellm) | LiteLLM-Routen |
| Ollama (Zone 2) | 192.168.178.41:11434 | LiteLLM, Hermes |
| Restic-Passwort | secrets/restic_password (root) | scripts/backup.sh |
| TTS/Immich/HAOS | compose .env | diverse Container |
