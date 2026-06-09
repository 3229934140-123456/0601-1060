import os
import click
from ..config import (
    ProjectConfig,
    Scene,
    save_config,
    load_config,
    CONFIG_FILENAME,
    SCENE_TYPES,
    DEFAULT_CATEGORIES
)


def init_project(
    working_dir: str,
    project_name: str,
    event_date: str = None,
    organizer: str = None,
    force: bool = False
) -> None:
    config_path = os.path.join(working_dir, CONFIG_FILENAME)

    if os.path.exists(config_path) and not force:
        raise click.ClickException(
            f"项目已存在于 {working_dir}，使用 --force 覆盖"
        )

    for scene_type in SCENE_TYPES:
        type_dir = os.path.join(working_dir, scene_type)
        os.makedirs(type_dir, exist_ok=True)

    docs_dir = os.path.join(working_dir, "docs")
    os.makedirs(docs_dir, exist_ok=True)

    assets_dir = os.path.join(working_dir, "assets")
    os.makedirs(assets_dir, exist_ok=True)

    packed_dir = os.path.join(working_dir, "packed")
    os.makedirs(packed_dir, exist_ok=True)

    readme_path = os.path.join(docs_dir, "audience_entry.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(f"# {project_name} - 观众入口说明\n\n")
        f.write("## 活动简介\n")
        f.write("请在此处填写活动简介...\n\n")
        f.write("## 进入方式\n")
        f.write("1. 访问活动网址\n")
        f.write("2. 使用账号登录\n")
        f.write("3. 选择感兴趣的展区或舞台\n\n")
        f.write("## 场景列表\n\n")
        f.write("| 场景名称 | 类型 | 分类 | 说明 |\n")
        f.write("|---------|------|------|------|\n")

    config = ProjectConfig(
        project_name=project_name,
        event_date=event_date,
        organizer=organizer
    )
    save_config(working_dir, config)


def add_scene(
    working_dir: str,
    scene_name: str,
    scene_type: str,
    category: str = None,
    display_name: str = None,
    description: str = None,
    copyright: str = None
) -> None:
    config = load_config(working_dir)
    if not config:
        raise click.ClickException(f"当前目录不是有效的 MST 项目，请先运行 'mst init'")

    if scene_type not in SCENE_TYPES:
        raise click.ClickException(
            f"场景类型必须是以下之一: {', '.join(SCENE_TYPES)}"
        )

    if category and category not in DEFAULT_CATEGORIES.get(scene_type, []):
        click.echo(
            f"警告: 分类 '{category}' 不在推荐列表中 "
            f"({', '.join(DEFAULT_CATEGORIES.get(scene_type, []))})"
        )

    if scene_name in config.scenes:
        raise click.ClickException(f"场景 '{scene_name}' 已存在")

    import re
    from ..config import NAMING_PATTERN
    if not re.match(NAMING_PATTERN, scene_name):
        raise click.ClickException(
            f"场景名称 '{scene_name}' 不符合命名规范。"
            f"请使用小写字母、数字和连字符（例如: my-scene-01）"
        )

    scene = Scene(
        name=scene_name,
        scene_type=scene_type,
        category=category,
        display_name=display_name,
        description=description,
        copyright=copyright
    )

    scene_dir = scene.get_path(working_dir)
    os.makedirs(scene_dir, exist_ok=True)

    desc_path = os.path.join(scene_dir, "description.md")
    if not os.path.exists(desc_path):
        with open(desc_path, "w", encoding="utf-8") as f:
            f.write(f"# {display_name or scene_name}\n\n")
            if description:
                f.write(f"{description}\n")
            else:
                f.write("请在此处填写场景描述...\n")

    config.scenes[scene_name] = scene
    save_config(working_dir, config)
