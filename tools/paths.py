"""Shared locations for the patch tools. Override with environment variables if yours differ."""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCH = os.path.join(REPO, "OCR-AGOT")
FORK_REPO = os.environ.get("OCR_FORK_REPO", os.path.join(os.path.dirname(REPO), "CK3-OCR-upstream-fork"))
FORK = os.path.join(FORK_REPO, "OCR-Support")
STEAM = os.environ.get("STEAM_APPS", r"C:\Program Files (x86)\Steam\steamapps")
AGOT = os.environ.get("AGOT_DIR", os.path.join(STEAM, "workshop", "content", "1158310", "2962333032"))
VANILLA = os.environ.get("CK3_GAME_DIR", os.path.join(STEAM, "common", "Crusader Kings III", "game"))
