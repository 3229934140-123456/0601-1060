import os
from dataclasses import dataclass, field
from typing import List, Dict, Optional
import json


CONFIG_FILENAME = "mst_config.json"
MANIFEST_FILENAME = "manifest.json"
REPORT_FILENAME = "report.md"
PACK_OUTPUT_DIRNAME = "packed"


SCENE_TYPES = ["exhibition", "stage"]


REQUIRED_FILES = {
    "exhibition": [
        "model.glb",
        "thumbnail.png",
        "description.md"
    ],
    "stage": [
        "model.glb",
        "thumbnail.png",
        "audio.mp3",
        "description.md"
    ]
}


ALLOWED_MODEL_EXT = [".glb", ".gltf", ".fbx", ".obj"]
ALLOWED_IMAGE_EXT = [".png", ".jpg", ".jpeg", ".webp"]
ALLOWED_AUDIO_EXT = [".mp3", ".wav", ".ogg", ".m4a"]


NAMING_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


DEFAULT_CATEGORIES = {
    "exhibition": ["tech", "art", "product", "education"],
    "stage": ["keynote", "panel", "performance", "workshop"]
}


@dataclass
class ResourceFile:
    filename: str
    filepath: str
    file_size: int
    file_type: str
    copyright: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "filename": self.filename,
            "filepath": self.filepath,
            "file_size": self.file_size,
            "file_type": self.file_type,
            "copyright": self.copyright,
            "notes": self.notes
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "ResourceFile":
        return cls(
            filename=data["filename"],
            filepath=data["filepath"],
            file_size=data["file_size"],
            file_type=data["file_type"],
            copyright=data.get("copyright"),
            notes=data.get("notes")
        )


@dataclass
class Scene:
    name: str
    scene_type: str
    category: Optional[str] = None
    display_name: Optional[str] = None
    description: Optional[str] = None
    resources: List[ResourceFile] = field(default_factory=list)
    copyright: Optional[str] = None
    audience_entry: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "scene_type": self.scene_type,
            "category": self.category,
            "display_name": self.display_name,
            "description": self.description,
            "resources": [r.to_dict() for r in self.resources],
            "copyright": self.copyright,
            "audience_entry": self.audience_entry
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Scene":
        return cls(
            name=data["name"],
            scene_type=data["scene_type"],
            category=data.get("category"),
            display_name=data.get("display_name"),
            description=data.get("description"),
            resources=[ResourceFile.from_dict(r) for r in data.get("resources", [])],
            copyright=data.get("copyright"),
            audience_entry=data.get("audience_entry")
        )

    def get_path(self, base_path: str) -> str:
        return os.path.join(base_path, self.scene_type, self.name)


@dataclass
class ProjectConfig:
    project_name: str
    version: str = "1.0.0"
    event_date: Optional[str] = None
    organizer: Optional[str] = None
    scenes: Dict[str, Scene] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "project_name": self.project_name,
            "version": self.version,
            "event_date": self.event_date,
            "organizer": self.organizer,
            "scenes": {name: scene.to_dict() for name, scene in self.scenes.items()}
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "ProjectConfig":
        scenes = {}
        for name, scene_data in data.get("scenes", {}).items():
            scenes[name] = Scene.from_dict(scene_data)
        return cls(
            project_name=data["project_name"],
            version=data.get("version", "1.0.0"),
            event_date=data.get("event_date"),
            organizer=data.get("organizer"),
            scenes=scenes
        )


def get_config_path(working_dir: str) -> str:
    return os.path.join(working_dir, CONFIG_FILENAME)


def load_config(working_dir: str) -> Optional[ProjectConfig]:
    config_path = get_config_path(working_dir)
    if not os.path.exists(config_path):
        return None
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return ProjectConfig.from_dict(data)


def save_config(working_dir: str, config: ProjectConfig) -> None:
    config_path = get_config_path(working_dir)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)


def get_file_type(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    if ext in ALLOWED_MODEL_EXT:
        return "model"
    elif ext in ALLOWED_IMAGE_EXT:
        return "image"
    elif ext in ALLOWED_AUDIO_EXT:
        return "audio"
    elif ext == ".md":
        return "document"
    else:
        return "other"


def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"
