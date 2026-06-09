import os
import shutil
import click
from typing import List, Optional
from ..config import (
    load_config,
    save_config,
    get_file_type,
    ResourceFile,
    ALLOWED_MODEL_EXT,
    ALLOWED_IMAGE_EXT,
    ALLOWED_AUDIO_EXT,
    NAMING_PATTERN
)
import re


def import_resource(
    working_dir: str,
    source_path: str,
    scene_name: str,
    target_name: Optional[str] = None,
    copyright: Optional[str] = None,
    notes: Optional[str] = None,
    move: bool = False
) -> str:
    config = load_config(working_dir)
    if not config:
        raise click.ClickException(f"当前目录不是有效的 MST 项目，请先运行 'mst init'")

    if scene_name not in config.scenes:
        raise click.ClickException(f"场景 '{scene_name}' 不存在，请先使用 'mst init --add-scene' 创建")

    if not os.path.exists(source_path):
        raise click.ClickException(f"源文件不存在: {source_path}")

    if not os.path.isfile(source_path):
        raise click.ClickException(f"源路径不是文件: {source_path}")

    scene = config.scenes[scene_name]
    scene_dir = scene.get_path(working_dir)

    ext = os.path.splitext(source_path)[1].lower()
    allowed_exts = ALLOWED_MODEL_EXT + ALLOWED_IMAGE_EXT + ALLOWED_AUDIO_EXT
    if ext not in allowed_exts:
        click.echo(
            f"警告: 文件扩展名 {ext} 不在推荐列表中 "
            f"({', '.join(allowed_exts)})"
        )

    if target_name:
        if not re.match(r"^[a-zA-Z0-9_-]+\.[a-zA-Z0-9]+$", target_name):
            raise click.ClickException(
                f"目标文件名 '{target_name}' 不符合规范。"
                f"请使用字母、数字、下划线和连字符"
            )
        final_name = target_name
    else:
        final_name = os.path.basename(source_path)

    target_path = os.path.join(scene_dir, final_name)
    if os.path.exists(target_path):
        raise click.ClickException(f"目标文件已存在: {target_path}")

    if move:
        shutil.move(source_path, target_path)
    else:
        shutil.copy2(source_path, target_path)

    file_size = os.path.getsize(target_path)
    file_type = get_file_type(target_path)

    resource = ResourceFile(
        filename=final_name,
        filepath=os.path.relpath(target_path, working_dir),
        file_size=file_size,
        file_type=file_type,
        copyright=copyright,
        notes=notes
    )

    scene.resources.append(resource)
    config.scenes[scene_name] = scene
    save_config(working_dir, config)

    return target_path


def import_batch(
    working_dir: str,
    source_dir: str,
    scene_name: str,
    copyright: Optional[str] = None,
    move: bool = False
) -> List[str]:
    if not os.path.isdir(source_dir):
        raise click.ClickException(f"源路径不是目录: {source_dir}")

    imported = []
    for filename in os.listdir(source_dir):
        source_path = os.path.join(source_dir, filename)
        if os.path.isfile(source_path):
            try:
                target = import_resource(
                    working_dir=working_dir,
                    source_path=source_path,
                    scene_name=scene_name,
                    copyright=copyright,
                    move=move
                )
                imported.append(target)
            except click.ClickException as e:
                click.echo(f"跳过 {filename}: {e.message}")
    return imported


def set_copyright(
    working_dir: str,
    scene_name: str,
    copyright: str,
    resource_filename: Optional[str] = None
) -> None:
    config = load_config(working_dir)
    if not config:
        raise click.ClickException(f"当前目录不是有效的 MST 项目，请先运行 'mst init'")

    if scene_name not in config.scenes:
        raise click.ClickException(f"场景 '{scene_name}' 不存在")

    scene = config.scenes[scene_name]

    if resource_filename:
        found = False
        for res in scene.resources:
            if res.filename == resource_filename:
                res.copyright = copyright
                found = True
                break
        if not found:
            raise click.ClickException(f"资源文件 '{resource_filename}' 不存在于场景 '{scene_name}'")
    else:
        scene.copyright = copyright

    config.scenes[scene_name] = scene
    save_config(working_dir, config)
