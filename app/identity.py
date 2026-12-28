"""Public identity. Keep the historical Qt organization stable."""

from pathlib import Path

from app import __version__

DISPLAY_NAME = "TomaCut"
VERSION_LABEL = f"v{__version__}"
PROJECT_FILTER = f"Proyecto {DISPLAY_NAME} (*.json)"
ORGANIZATION_NAME = "Clipper Local"
ICON_PATH = Path(__file__).with_name("brand") / "icon.ico"
