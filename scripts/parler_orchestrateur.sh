#!/usr/bin/env bash
# Ouvre une conversation avec l'orchestrateur (Opus) pour demander des modifications
# en langage naturel : ajouter un concurrent, retirer une source, changer le rapport…
# L'orchestrateur applique le Mode 2 de CLAUDE.md : il modifie la configuration, pas les rapports à la main.
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

claude --model opus \
  --append-system-prompt "Tu es en Mode 2 (conversation avec l'utilisateur). Réponds simplement, sans jargon technique."
