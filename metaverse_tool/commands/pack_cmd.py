import os
import json
import shutil
import zipfile
import click
from typing import List, Optional, Tuple
from datetime import datetime
from ..config import (
    load_config,
    save_config,
    format_file_size,
    MANIFEST_FILENAME,
    PACK_OUTPUT_DIRNAME,
    Scene
)
from .list_cmd import get_scenes_to_check
from .check_cmd import run_checks


def generate_manifest(working_dir: str, scene: Scene) -> dict:
    scene_dir = scene.get_path(working_dir)
    files = []

    for res in scene.resources:
        full_path = os.path.join(working_dir, res.filepath)
        if os.path.exists(full_path):
            files.append({
                "name": res.filename,
                "path": res.filepath,
                "size": res.file_size,
                "type": res.file_type,
                "copyright": res.copyright,
                "checksum": None
            })

    desc_path = os.path.join(scene_dir, "description.md")
    if os.path.exists(desc_path):
        files.append({
            "name": "description.md",
            "path": os.path.relpath(desc_path, working_dir),
            "size": os.path.getsize(desc_path),
            "type": "document",
            "copyright": None,
            "checksum": None
        })

    return {
        "scene_name": scene.name,
        "scene_type": scene.scene_type,
        "display_name": scene.display_name,
        "category": scene.category,
        "description": scene.description,
        "copyright": scene.copyright,
        "audience_entry": scene.audience_entry,
        "pack_time": datetime.now().isoformat(),
        "files": files,
        "total_size": sum(f["size"] for f in files)
    }


def pack_scene(
    working_dir: str,
    scene: Scene,
    output_dir: str,
    skip_check: bool = False
) -> Optional[str]:
    if not skip_check:
        check_result = run_checks(working_dir, scene_filter=scene.name)
        if check_result.error_count > 0:
            click.echo(click.style(
                f"场景 '{scene.name}' 有 {check_result.error_count} 个错误，跳过打包",
                fg="red"
            ))
            return None

    scene_dir = scene.get_path(working_dir)
    if not os.path.exists(scene_dir):
        click.echo(click.style(f"场景目录不存在: {scene_dir}", fg="red"))
        return None

    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    zip_filename = f"{scene.name}-{timestamp}.zip"
    zip_path = os.path.join(output_dir, zip_filename)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(scene_dir):
            for filename in files:
                file_path = os.path.join(root, filename)
                arcname = os.path.relpath(file_path, os.path.dirname(scene_dir))
                zf.write(file_path, arcname)

        manifest = generate_manifest(working_dir, scene)
        manifest_json = json.dumps(manifest, indent=2, ensure_ascii=False)
        zf.writestr(
            os.path.join(scene.scene_type, scene.name, MANIFEST_FILENAME),
            manifest_json
        )

    zip_size = os.path.getsize(zip_path)
    click.echo(click.style(
        f"✓ 打包完成: {zip_filename} ({format_file_size(zip_size)})",
        fg="green"
    ))
    return zip_path


def pack_all(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None,
    skip_check: bool = False,
    output_dir: Optional[str] = None
) -> Tuple[List[str], List[str]]:
    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)

    if not scenes:
        click.echo("未找到匹配的场景")
        return [], []

    if output_dir is None:
        output_dir = os.path.join(working_dir, PACK_OUTPUT_DIRNAME)

    packed = []
    skipped = []

    for name, scene in sorted(scenes.items()):
        click.echo(f"正在打包场景: {name}...")
        result = pack_scene(working_dir, scene, output_dir, skip_check)
        if result:
            packed.append(result)
        else:
            skipped.append(name)

    if packed:
        click.echo("")
        click.echo(click.style(f"成功打包 {len(packed)} 个场景", fg="green"))

    if skipped:
        click.echo(click.style(f"跳过 {len(skipped)} 个场景: {', '.join(skipped)}", fg="yellow"))

    return packed, skipped


def copy_for_upload(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None,
    output_dir: Optional[str] = None,
    skip_check: bool = False
) -> Optional[str]:
    if not skip_check:
        check_result = run_checks(working_dir, scene_filter, scene_type_filter)
        if check_result.error_count > 0:
            click.echo(click.style(
                f"存在 {check_result.error_count} 个错误，请先修复后再打包",
                fg="red"
            ))
            return None

    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)
    if not scenes:
        click.echo("未找到匹配的场景")
        return None

    if output_dir is None:
        output_dir = os.path.join(working_dir, PACK_OUTPUT_DIRNAME)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    upload_dir = os.path.join(output_dir, f"upload-{timestamp}")
    os.makedirs(upload_dir, exist_ok=True)

    for name, scene in sorted(scenes.items()):
        target_scene_dir = os.path.join(upload_dir, scene.scene_type, scene.name)
        os.makedirs(target_scene_dir, exist_ok=True)

        scene_dir = scene.get_path(working_dir)
        for filename in os.listdir(scene_dir):
            src_path = os.path.join(scene_dir, filename)
            if os.path.isfile(src_path):
                shutil.copy2(src_path, os.path.join(target_scene_dir, filename))

        manifest = generate_manifest(working_dir, scene)
        manifest_path = os.path.join(target_scene_dir, MANIFEST_FILENAME)
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)

        click.echo(f"  {scene.scene_type}/{scene.name} → OK")

    project_manifest = {
        "project_name": load_config(working_dir).project_name,
        "pack_time": datetime.now().isoformat(),
        "scene_count": len(scenes),
        "scenes": list(scenes.keys())
    }
    project_manifest_path = os.path.join(upload_dir, MANIFEST_FILENAME)
    with open(project_manifest_path, "w", encoding="utf-8") as f:
        json.dump(project_manifest, f, indent=2, ensure_ascii=False)

    click.echo(click.style(f"\n上传目录已准备: {upload_dir}", fg="green"))
    return upload_dir
