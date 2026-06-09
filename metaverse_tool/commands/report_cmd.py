import os
import json
import click
from typing import Dict, List, Optional
from datetime import datetime
from ..config import (
    load_config,
    format_file_size,
    REPORT_FILENAME,
    SCENE_TYPES,
    Scene,
    ResourceFile
)
from .list_cmd import get_scenes_to_check, get_missing_files
from .check_cmd import (
    run_checks,
    CheckResult,
    CheckIssue,
    SEVERITY_ERROR,
    SEVERITY_WARNING,
    SEVERITY_INFO
)


def generate_stats(working_dir: str, scenes: Dict[str, Scene]) -> dict:
    stats = {
        "scene_count": len(scenes),
        "by_type": {},
        "total_resources": 0,
        "total_size": 0,
        "by_file_type": {"model": 0, "image": 0, "audio": 0, "document": 0, "other": 0},
        "by_file_type_size": {"model": 0, "image": 0, "audio": 0, "document": 0, "other": 0},
        "with_copyright": 0,
        "resources_with_copyright": 0,
        "missing_copyright_scenes": [],
        "missing_required_files": {}
    }

    for st in SCENE_TYPES:
        stats["by_type"][st] = 0

    for name, scene in scenes.items():
        stats["by_type"][scene.scene_type] = stats["by_type"].get(scene.scene_type, 0) + 1

        if scene.copyright:
            stats["with_copyright"] += 1
        else:
            stats["missing_copyright_scenes"].append(name)

        missing = get_missing_files(working_dir, scene)
        if missing:
            stats["missing_required_files"][name] = missing

        for res in scene.resources:
            stats["total_resources"] += 1
            stats["total_size"] += res.file_size
            stats["by_file_type"][res.file_type] = stats["by_file_type"].get(res.file_type, 0) + 1
            stats["by_file_type_size"][res.file_type] = stats["by_file_type_size"].get(res.file_type, 0) + res.file_size
            if res.copyright:
                stats["resources_with_copyright"] += 1

    return stats


def generate_audience_entry_doc(working_dir: str, scenes: Dict[str, Scene]) -> str:
    config = load_config(working_dir)
    lines = []

    lines.append(f"# {config.project_name} - 观众入口说明")
    lines.append("")
    if config.event_date:
        lines.append(f"**活动日期**: {config.event_date}")
    if config.organizer:
        lines.append(f"**主办方**: {config.organizer}")
    lines.append("")

    lines.append("## 活动简介")
    lines.append("")
    lines.append("欢迎参加本次元宇宙活动！以下是活动场景导览。")
    lines.append("")

    lines.append("## 进入方式")
    lines.append("")
    lines.append("1. 使用浏览器访问活动入口链接")
    lines.append("2. 使用活动账号登录（或使用游客身份）")
    lines.append("3. 在大厅中选择感兴趣的展区或舞台进入")
    lines.append("")

    for scene_type in SCENE_TYPES:
        type_scenes = {n: s for n, s in scenes.items() if s.scene_type == scene_type}
        if not type_scenes:
            continue

        type_label = "展区" if scene_type == "exhibition" else "舞台"
        lines.append(f"## {type_label}列表")
        lines.append("")
        lines.append(f"| 名称 | 显示名称 | 分类 | 说明 | 版权 |")
        lines.append("|------|---------|------|------|------|")

        for name, scene in sorted(type_scenes.items()):
            display_name = scene.display_name or name
            category = scene.category or "-"
            description = scene.description or (scene.audience_entry or "点击进入查看详情")
            if len(description) > 50:
                description = description[:47] + "..."
            copyright_info = scene.copyright or "-"
            lines.append(f"| {name} | {display_name} | {category} | {description} | {copyright_info} |")

        lines.append("")

    lines.append("## 注意事项")
    lines.append("")
    lines.append("- 建议使用 Chrome 或 Edge 浏览器获得最佳体验")
    lines.append("- 首次进入场景可能需要加载资源，请耐心等待")
    lines.append("- 如遇技术问题，请联系活动支持人员")
    lines.append("")

    return "\n".join(lines)


def generate_markdown_report(
    working_dir: str,
    check_result: CheckResult,
    stats: dict,
    scenes: Dict[str, Scene]
) -> str:
    config = load_config(working_dir)
    lines = []

    lines.append(f"# {config.project_name} - 场景资源检查报告")
    lines.append("")
    lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    if config.version:
        lines.append(f"**项目版本**: {config.version}")
    lines.append("")

    lines.append("## 总体概览")
    lines.append("")
    lines.append(f"- **场景总数**: {stats['scene_count']}")
    for st in SCENE_TYPES:
        type_label = "展区" if st == "exhibition" else "舞台"
        lines.append(f"  - {type_label}: {stats['by_type'].get(st, 0)}")
    lines.append(f"- **资源总数**: {stats['total_resources']}")
    lines.append(f"- **资源总大小**: {format_file_size(stats['total_size'])}")
    lines.append("")

    lines.append("### 按文件类型统计")
    lines.append("")
    lines.append("| 类型 | 数量 | 大小 |")
    lines.append("|------|------|------|")
    type_labels = {"model": "模型", "image": "图片", "audio": "音频", "document": "文档", "other": "其他"}
    for ftype, count in stats["by_file_type"].items():
        if count > 0:
            lines.append(f"| {type_labels.get(ftype, ftype)} | {count} | {format_file_size(stats['by_file_type_size'].get(ftype, 0))} |")
    lines.append("")

    lines.append("### 版权信息统计")
    lines.append("")
    lines.append(f"- 已设置版权的场景: {stats['with_copyright']}/{stats['scene_count']}")
    lines.append(f"- 已设置版权的资源: {stats['resources_with_copyright']}/{stats['total_resources']}")
    if stats["missing_copyright_scenes"]:
        lines.append(f"- 缺少版权的场景: {', '.join(stats['missing_copyright_scenes'])}")
    lines.append("")

    lines.append("## 问题汇总")
    lines.append("")
    lines.append(f"- **错误**: {check_result.error_count}")
    lines.append(f"- **警告**: {check_result.warning_count}")
    lines.append(f"- **提示**: {check_result.info_count}")
    lines.append("")

    if check_result.issues:
        severity_labels = {
            SEVERITY_ERROR: "错误",
            SEVERITY_WARNING: "警告",
            SEVERITY_INFO: "提示"
        }

        for severity in [SEVERITY_ERROR, SEVERITY_WARNING, SEVERITY_INFO]:
            issues = [i for i in check_result.issues if i.severity == severity]
            if issues:
                lines.append(f"### {severity_labels[severity]} ({len(issues)})")
                lines.append("")
                lines.append("| 场景 | 类别 | 描述 | 文件 |")
                lines.append("|------|------|------|------|")
                for issue in issues:
                    file = issue.file or "-"
                    lines.append(f"| {issue.scene_name} | {issue.category} | {issue.message} | {file} |")
                lines.append("")

    if stats["missing_required_files"]:
        lines.append("## 缺失必需文件")
        lines.append("")
        for scene_name, missing in stats["missing_required_files"].items():
            lines.append(f"- **{scene_name}**: {', '.join(missing)}")
        lines.append("")

    lines.append("## 场景详情")
    lines.append("")
    for name, scene in sorted(scenes.items()):
        type_label = "展区" if scene.scene_type == "exhibition" else "舞台"
        lines.append(f"### {name} ({type_label})")
        lines.append("")
        if scene.display_name:
            lines.append(f"- **显示名称**: {scene.display_name}")
        if scene.category:
            lines.append(f"- **分类**: {scene.category}")
        if scene.description:
            lines.append(f"- **描述**: {scene.description}")
        if scene.copyright:
            lines.append(f"- **版权**: {scene.copyright}")
        lines.append(f"- **资源数**: {len(scene.resources)}")

        scene_size = sum(r.file_size for r in scene.resources)
        lines.append(f"- **资源大小**: {format_file_size(scene_size)}")
        lines.append("")

        if scene.resources:
            lines.append("| 文件名 | 类型 | 大小 | 版权 |")
            lines.append("|--------|------|------|------|")
            for res in scene.resources:
                ftype = type_labels.get(res.file_type, res.file_type)
                copyright_info = res.copyright or "-"
                lines.append(f"| {res.filename} | {ftype} | {format_file_size(res.file_size)} | {copyright_info} |")
            lines.append("")

    return "\n".join(lines)


def generate_report(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None,
    output_path: Optional[str] = None,
    include_audience_entry: bool = True,
    format: str = "markdown"
) -> str:
    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)
    if not scenes:
        raise click.ClickException("未找到匹配的场景")

    check_result = run_checks(working_dir, scene_filter, scene_type_filter)
    stats = generate_stats(working_dir, scenes)

    if format == "json":
        report_data = {
            "project_name": load_config(working_dir).project_name,
            "generated_at": datetime.now().isoformat(),
            "stats": stats,
            "issues": [
                {
                    "scene": i.scene_name,
                    "severity": i.severity,
                    "category": i.category,
                    "message": i.message,
                    "file": i.file
                }
                for i in check_result.issues
            ],
            "scenes": {
                name: {
                    "type": scene.scene_type,
                    "display_name": scene.display_name,
                    "category": scene.category,
                    "copyright": scene.copyright,
                    "resources": [r.to_dict() for r in scene.resources]
                }
                for name, scene in scenes.items()
            }
        }
        content = json.dumps(report_data, indent=2, ensure_ascii=False)
        default_filename = "report.json"
    else:
        content = generate_markdown_report(working_dir, check_result, stats, scenes)
        if include_audience_entry:
            content += "\n\n---\n\n"
            content += generate_audience_entry_doc(working_dir, scenes)
        default_filename = REPORT_FILENAME

    if output_path is None:
        output_path = os.path.join(working_dir, default_filename)
    elif os.path.isdir(output_path):
        output_path = os.path.join(output_path, default_filename)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    return output_path


def update_audience_entry(
    working_dir: str,
    scene_filter: Optional[str] = None,
    scene_type_filter: Optional[str] = None
) -> str:
    config = load_config(working_dir)
    if not config:
        raise click.ClickException(f"当前目录不是有效的 MST 项目，请先运行 'mst init'")

    scenes = get_scenes_to_check(working_dir, scene_filter, scene_type_filter)
    content = generate_audience_entry_doc(working_dir, scenes)

    docs_dir = os.path.join(working_dir, "docs")
    os.makedirs(docs_dir, exist_ok=True)
    output_path = os.path.join(docs_dir, "audience_entry.md")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    return output_path
