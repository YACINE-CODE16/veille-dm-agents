#!/usr/bin/env bash
# Lance un cycle de veille complet, sans intervention humaine.
# Appelé par cron toutes les deux semaines (voir scripts/crontab.example).
#
# Claude Code tourne en mode non interactif (-p) avec l'abonnement Claude :
# l'authentification se fait une fois avec `claude setup-token`, puis le jeton est
# fourni par la variable CLAUDE_CODE_OAUTH_TOKEN (fichier .env, jamais commité).
set -euo pipefail

cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

CYCLE="$(date +%F)"
mkdir -p logs

claude -p "Lance le cycle de veille du ${CYCLE}. Suis exactement le Mode 1 de CLAUDE.md." \
  --model opus \
  --max-turns 80 \
  --output-format json \
  > "logs/cycle-${CYCLE}.json" 2> "logs/cycle-${CYCLE}.err"

echo "Cycle ${CYCLE} terminé — compte rendu : logs/compte_rendu_${CYCLE}.md"
