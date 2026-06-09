import os
import re
import click
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from ..config import (
    load_config,
    format_file_size,
    REQUIRED_FILES,
    NAMING_PATTERN,
    ALLOWED_MODEL_EXT,
    ALLOWED_IMAGE_EXT,
    ALLOWED_AUDIO_EXT,
    Scene,
    ResourceFile
)
from .list_cmd import get_scenes_to_check, scan_actual_files


SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"


@dataclass
class CheckIssue:
    scene_name: str
    severity: str
    category: str
    message: str
    file: Optional[str] = None

    def format(self) -> str:
        prefix = {
            SEVERITY_ERROR: click.style("[错误]", fg="red", bold=True),
            SEVERITY_WARNING: click.style("[警告]", fg="yellow"),
            SEVERITY_INFO: click.style("[提示]", fg="blue")
        }.get(self.severity, "[?]")

        line = f"{prefix} [{self.scene_name}] {self.category}: {self.message}"
        if self.file:
            line += f" ({self.file})"
        return line


@dataclass
class CheckResult:
    issues: List[CheckIssue] = field(default_factory=list)
    stats: Dict = field(default_factory=dict)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == SEVERITY_ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == SEVERITY_WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == SEVERITY_INFO)


def check_naming(
    working_dir: str,
    scene: Scene,
    result: CheckResult
) -> None:
    if not re.match(NAMING_PATTERN, scene.name):
        result.issues.append(CheckIssue(
            scene_name=scene.name,
            severity=SEVERITY_ERROR,
            category="命名规范",
            message=f"场景名称 '{scene.name}' 不符合命名规范（小写字母、数字、连字符）"
        ))

    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    for filename in actual_files:
        name_part = os.path.splitext(filename)[0]
        if not re.match(r"^[a-zA-Z0-9_-]+$", name_part):
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_WARNING,
                category="命名规范",
                message=f"文件名 '{filename}' 建议仅使用字母、数字、下划线和连字符",
                file=filename
            ))


def check_required_files(
    working_dir: str,
    scene: Scene,
    result: CheckResult
) -> None:
    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    required = REQUIRED_FILES.get(scene.scene_type, [])

    for req_file in required:
        if req_file not in actual_files:
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_ERROR,
                category="必需文件",
                message=f"缺少必需文件 '{req_file}'",
                file=req_file
            ))


def check_resource_registration(
    working_dir: str,
    scene: Scene,
    result: CheckResult
) -> None:
    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    registered = {r.filename for r in scene.resources}

    for filename in actual_files:
        if filename == "description.md":
            continue
        if filename not in registered:
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_WARNING,
                category="资源登记",
                message=f"文件 '{filename}' 存在但未在清单中登记",
                file=filename
            ))

    for res in scene.resources:
        full_path = os.path.join(working_dir, res.filepath)
        if not os.path.exists(full_path):
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_ERROR,
                category="资源登记",
                message=f"已登记文件 '{res.filename}' 不存在于磁盘上",
                file=res.filename
            ))


def check_file_types(
    working_dir: str,
    scene: Scene,
    result: CheckResult
) -> None:
    scene_dir = scene.get_path(working_dir)
    actual_files = scan_actual_files(scene_dir)
    allowed_exts = set(ALLOWED_MODEL_EXT + ALLOWED_IMAGE_EXT + ALLOWED_AUDIO_EXT)

    for filename in actual_files:
        ext = os.path.splitext(filename)[1].lower()
        if ext == ".md":
            continue
        if ext not in allowed_exts:
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_WARNING,
                category="文件类型",
                message=f"文件类型 '{ext}' 不在推荐格式列表中",
                file=filename
            ))


def check_copyright(
    working_dir: str,
    scene: Scene,
    result: CheckResult
) -> None:
    if not scene.copyright:
        result.issues.append(CheckIssue(
            scene_name=scene.name,
            severity=SEVERITY_INFO,
            category="版权信息",
            message="场景未设置版权信息"
        ))

    for res in scene.resources:
        if not res.copyright:
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_INFO,
                category="版权信息",
                message=f"资源 '{res.filename}' 未设置版权信息",
                file=res.filename
            ))


def check_file_sizes(
    working_dir: str,
    scene: Scene,
    result: CheckResult,
    max_model_mb: int = 100,
    max_image_mb: int = 10,
    max_audio_mb: int = 50
) -> None:
    for res in scene.resources:
        full_path = os.path.join(working_dir, res.filepath)
        if not os.path.exists(full_path):
            continue

        size_mb = res.file_size / (1024 * 1024)
        max_mb = None
        type_label = ""

        if res.file_type == "model":
            max_mb = max_model_mb
            type_label = "模型"
        elif res.file_type == "image":
            max_mb = max_image_mb
            type_label = "图片"
        elif res.file_type == "audio":
            max_mb = max_audio_mb
            type_label = "音频"

        if max_mb and size_mb > max_mb:
            result.issues.append(CheckIssue(
                scene_name=scene.name,
                severity=SEVERITY_WARNING,
                category="文件大小",
                message=f"{type_label}文件过大 ({size_mb:.1f}MB > {max_mb}MB)",
                file=res.filename
            ))


def run_checks(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None,
    skip_copyright: bool = False,
    skip_size: bool = False
) -> CheckResult:
    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)
    result = CheckResult()
    result.stats["scene_count"] = len(scenes)
    result.stats["total_size"] = 0
    result.stats["resource_count"] = 0

    if not scenes:
        return result

    for name, scene in sorted(scenes.items()):
        check_naming(working_dir, scene, result)
        check_required_files(working_dir, scene, result)
        check_resource_registration(working_dir, scene, result)
        check_file_types(working_dir, scene, result)

        if not skip_copyright:
            check_copyright(working_dir, scene, result)
        if not skip_size:
            check_file_sizes(working_dir, scene, result)

        for res in scene.resources:
            result.stats["total_size"] += res.file_size
            result.stats["resource_count"] += 1

    return result


def print_check_result(result: CheckResult, verbose: bool = False) -> None:
    if not result.issues:
        click.echo(click.style("✓ 所有检查通过！", fg="green", bold=True))
    else:
        for issue in sorted(result.issues, key=lambda x: (x.severity, x.scene_name)):
            if not verbose and issue.severity == SEVERITY_INFO:
                continue
            click.echo(issue.format())

    click.echo("")
    click.echo(f"检查统计:")
    click.echo(f"  场景数: {result.stats.get('scene_count', 0)}")
    click.echo(f"  资源数: {result.stats.get('resource_count', 0)}")
    click.echo(f"  总大小: {format_file_size(result.stats.get('total_size', 0))}")
    click.echo("")
    click.echo(f"问题统计:")
    if result.error_count > 0:
        click.echo(click.style(f"  错误: {result.error_count}", fg="red"))
    if result.warning_count > 0:
        click.echo(click.style(f"  警告: {result.warning_count}", fg="yellow"))
    if result.info_count > 0:
        click.echo(click.style(f"  提示: {result.info_count}", fg="blue"))

    if result.error_count == 0 and result.warning_count == 0:
        click.echo(click.style("  无问题！", fg="green"))
