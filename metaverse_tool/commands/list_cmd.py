import os
import click
from typing import Dict, List, Optional, Tuple
from ..config import (
    load_config,
    format_file_size,
    REQUIRED_FILES,
    Scene,
    SCENE_TYPES
)


def get_scenes_to_check(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None
) -> Dict[str, Scene]:
    config = load_config(working_dir)
    if not config:
        raise click.ClickException(f"当前目录不是有效的 MST 项目，请先运行 'mst init'")

    result = {}
    for name, scene in config.scenes.items():
        if scene_filter and name != scene_filter:
            continue
        if scene_type_filter and scene.scene_type != scene_type_filter:
            continue
        result[name] = scene
    return result


def scan_actual_files(scene_dir: str) -> List[str]:
    if not os.path.exists(scene_dir):
        return []
    return [f for f in os.listdir(scene_dir) if os.path.isfile(os.path.join(scene_dir, f))]


def get_missing_files(
    working_dir: str,
    scene: Scene
) -> List[str]:
    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    required = REQUIRED_FILES.get(scene.scene_type, [])
    missing = []
    for req_file in required:
        if req_file not in actual_files:
            missing.append(req_file)
    return missing


def get_unregistered_files(
    working_dir: str,
    scene: Scene
) -> List[str]:
    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    registered = {r.filename for r in scene.resources}
    unregistered = []
    for f in actual_files:
        if f == "description.md":
            continue
        if f not in registered:
            unregistered.append(f)
    return unregistered


def list_scenes(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None,
    show_missing: bool = False,
    show_resources: bool = False,
    show_sizes: bool = False
) -> Tuple[int, Dict]:
    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)

    if not scenes:
        click.echo("未找到匹配的场景")
        return 0, {}

    stats = {"total_scenes": len(scenes), "total_resources": 0, "total_size": 0}
    scenes_by_type = {t: [] for t in SCENE_TYPES}

    for name, scene in sorted(scenes.items()):
        scenes_by_type[scene.scene_type].append(scene)

        scene_header = f"[{scene.scene_type.upper()}] {name}"
        if scene.display_name:
            scene_header += f" ({scene.display_name})"
        if scene.category:
            scene_header += f" <{scene.category}>"
        click.echo(click.style(scene_header, fg="cyan", bold=True))

        if scene.copyright:
            click.echo(f"  版权: {scene.copyright}")

        missing = get_missing_files(working_dir, scene)
        unregistered = get_unregistered_files(working_dir, scene)

        if show_missing and missing:
            click.echo(click.style(f"  缺失文件 ({len(missing)}):", fg="red"))
            for m in missing:
                click.echo(f"    - {m}")

        if show_resources and scene.resources:
            click.echo(f"  已登记资源 ({len(scene.resources)}):")
            for res in scene.resources:
                line = f"    - {res.filename}"
                if show_sizes:
                    line += f" [{format_file_size(res.file_size)}]"
                if res.file_type:
                    line += f" <{res.file_type}>"
                if res.copyright:
                    copyright_text = res.copyright if res.copyright.startswith("©") else f"©{res.copyright}"
                    line += f" {copyright_text}"
                click.echo(line)
                stats["total_resources"] += 1
                stats["total_size"] += res.file_size

        if unregistered:
            click.echo(click.style(f"  未登记文件 ({len(unregistered)}):", fg="yellow"))
            for u in unregistered:
                click.echo(f"    ! {u}")

        click.echo("")

    for scene_type in SCENE_TYPES:
        if scenes_by_type[scene_type]:
            click.echo(f"{scene_type} 场景总数: {len(scenes_by_type[scene_type])}")

    if show_sizes:
        click.echo(f"\n总资源数: {stats['total_resources']}")
        click.echo(f"总资源大小: {format_file_size(stats['total_size'])}")

    return len(scenes), stats
