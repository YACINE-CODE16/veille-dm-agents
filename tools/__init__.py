"""Outils déterministes appelés par les agents (via Bash) : lecture/écriture du Sheet,
normalisation, export Power BI et génération du PowerPoint.

Principe : les agents décident, le code exécute. Tout ce qui doit être exact et répétable
(formats, dédoublonnage, mise en page) est dans ces modules, pas dans un prompt.
"""
