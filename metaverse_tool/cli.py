import os
import sys
import click
from . import __version__
from .config import SCENE_TYPES, DEFAULT_CATEGORIES
from .commands.init_cmd import init_project, add_scene as create_scene
from .commands.import_cmd import import_resource, import_batch, set_copyright
from .commands.list_cmd import list_scenes
from .commands.check_cmd import run_checks, print_check_result
from .commands.pack_cmd import pack_all, copy_for_upload
from .commands.report_cmd import generate_report, update_audience_entry


@click.group()
@click.version_option(version=__version__, prog_name="mst")
@click.option("--path", "-p", type=click.Path(), default=".", help="工作目录路径")
@click.pass_context
def cli(ctx, path):
    """元宇宙场景资源命令行工具 (Metaverse Scene Tool)

    用于虚拟活动制作人员在提交场景前做本地整理。
    """
    ctx.ensure_object(dict)
    ctx.obj["working_dir"] = os.path.abspath(path)


@cli.command()
@click.argument("project_name", required=False)
@click.option("--event-date", help="活动日期 (YYYY-MM-DD)")
@click.option("--organizer", help="主办方名称")
@click.option("--force", "-f", is_flag=True, help="强制覆盖已存在的项目")
@click.option(
    "--add-scene",
    nargs=3,
    type=(str, click.Choice(SCENE_TYPES), str),
    multiple=True,
    metavar="NAME TYPE CATEGORY",
    help="同时创建场景，格式: 名称 类型(展区exhibition/舞台stage) 分类"
)
@click.option("--display-name", help="场景显示名称（配合 --add-scene 使用）")
@click.option("--description", help="场景描述（配合 --add-scene 使用）")
@click.option("--copyright", "copyright_info", help="场景版权信息（配合 --add-scene 使用）")
@click.pass_context
def init(ctx, project_name, event_date, organizer, force, add_scene, display_name, description, copyright_info):
    """初始化活动资源目录结构

    PROJECT_NAME: 项目/活动名称
    """
    working_dir = ctx.obj["working_dir"]

    if not project_name:
        project_name = os.path.basename(working_dir) or "metaverse-event"

    click.echo(f"正在初始化项目: {project_name}")
    init_project(working_dir, project_name, event_date, organizer, force)
    click.echo(click.style(f"✓ 项目 '{project_name}' 已初始化", fg="green"))

    if add_scene:
        for name, scene_type, category in add_scene:
            click.echo(f"正在创建场景: {name} ({scene_type}/{category})")
            create_scene(
                working_dir=working_dir,
                scene_name=name,
                scene_type=scene_type,
                category=category,
                display_name=display_name,
                description=description,
                copyright=copyright_info
            )
            type_label = "展区" if scene_type == "exhibition" else "舞台"
            click.echo(click.style(f"  ✓ {type_label} '{name}' 已创建", fg="green"))


@cli.command("import")
@click.argument("source", type=click.Path(exists=True))
@click.option("--scene", "-s", required=True, help="目标场景名称")
@click.option("--name", "-n", "target_name", help="重命名目标文件")
@click.option("--copyright", "copyright_info", help="资源版权信息")
@click.option("--notes", help="资源备注")
@click.option("--batch", is_flag=True, help="批量导入目录中的所有文件")
@click.option("--move", is_flag=True, help="移动文件而非复制")
@click.pass_context
def import_cmd(ctx, source, scene, target_name, copyright_info, notes, batch, move):
    """导入模型、图片和音频资源

    SOURCE: 源文件路径（或 --batch 模式下的源目录路径）
    """
    working_dir = ctx.obj["working_dir"]

    if batch:
        click.echo(f"正在批量导入目录: {source}")
        imported = import_batch(
            working_dir=working_dir,
            source_dir=source,
            scene_name=scene,
            copyright=copyright_info,
            move=move
        )
        if imported:
            click.echo(click.style(f"✓ 成功导入 {len(imported)} 个文件", fg="green"))
        else:
            click.echo(click.style("没有文件被导入", fg="yellow"))
    else:
        click.echo(f"正在导入: {source} → {scene}")
        target = import_resource(
            working_dir=working_dir,
            source_path=source,
            scene_name=scene,
            target_name=target_name,
            copyright=copyright_info,
            notes=notes,
            move=move
        )
        click.echo(click.style(f"✓ 已导入: {target}", fg="green"))


@cli.command()
@click.option("--scene", "-s", "scene_filter", help="只显示指定场景")
@click.option("--type", "-t", "type_filter", type=click.Choice(SCENE_TYPES), help="按场景类型过滤")
@click.option("--missing", "-m", is_flag=True, help="显示缺失的必需文件")
@click.option("--resources", "-r", is_flag=True, help="显示已登记的资源列表")
@click.option("--sizes", is_flag=True, help="显示文件大小信息")
@click.pass_context
def list(ctx, scene_filter, type_filter, missing, resources, sizes):
    """列出场景、资源和缺失文件"""
    working_dir = ctx.obj["working_dir"]
    list_scenes(
        working_dir=working_dir,
        scene_filter=scene_filter,
        scene_type_filter=type_filter,
        show_missing=missing,
        show_resources=resources,
        show_sizes=sizes
    )


@cli.command()
@click.option("--scene", "-s", "scene_filter", help="只检查指定场景")
@click.option("--type", "-t", "type_filter", type=click.Choice(SCENE_TYPES), help="按场景类型过滤")
@click.option("--skip-copyright", is_flag=True, help="跳过版权信息检查")
@click.option("--skip-size", is_flag=True, help="跳过文件大小检查")
@click.option("--verbose", "-v", is_flag=True, help="显示详细信息（包括提示级别）")
@click.option("--strict", is_flag=True, help="有错误时返回非零退出码")
@click.pass_context
def check(ctx, scene_filter, type_filter, skip_copyright, skip_size, verbose, strict):
    """检查命名规范、资源完整性"""
    working_dir = ctx.obj["working_dir"]
    click.echo("正在运行检查...")
    click.echo("")

    result = run_checks(
        working_dir=working_dir,
        scene_filter=scene_filter,
        scene_type_filter=type_filter,
        skip_copyright=skip_copyright,
        skip_size=skip_size
    )
    print_check_result(result, verbose=verbose)

    if strict and result.error_count > 0:
        sys.exit(1)


@cli.command()
@click.option("--scene", "-s", "scene_filter", help="只打包指定场景")
@click.option("--type", "-t", "type_filter", type=click.Choice(SCENE_TYPES), help="按场景类型过滤")
@click.option("--output", "-o", "output_dir", type=click.Path(), help="输出目录")
@click.option("--skip-check", is_flag=True, help="跳过打包前的检查")
@click.option("--upload-dir", is_flag=True, help="生成上传目录结构而非 zip 包")
@click.pass_context
def pack(ctx, scene_filter, type_filter, output_dir, skip_check, upload_dir):
    """打包待上传文件"""
    working_dir = ctx.obj["working_dir"]

    if upload_dir:
        click.echo("正在准备上传目录...")
        result = copy_for_upload(
            working_dir=working_dir,
            scene_filter=scene_filter,
            scene_type_filter=type_filter,
            output_dir=output_dir,
            skip_check=skip_check
        )
        if result:
            click.echo(click.style(f"上传目录已准备: {result}", fg="green"))
    else:
        click.echo("正在打包场景...")
        click.echo("")
        pack_all(
            working_dir=working_dir,
            scene_filter=scene_filter,
            scene_type_filter=type_filter,
            skip_check=skip_check,
            output_dir=output_dir
        )


@cli.command()
@click.option("--scene", "-s", "scene_filter", help="只包含指定场景")
@click.option("--type", "-t", "type_filter", type=click.Choice(SCENE_TYPES), help="按场景类型过滤")
@click.option("--output", "-o", "output_path", type=click.Path(), help="输出文件路径")
@click.option("--format", "report_format", type=click.Choice(["markdown", "json"]), default="markdown", help="报告格式")
@click.option("--no-audience-entry", is_flag=True, help="不包含观众入口说明")
@click.option("--audience-entry-only", is_flag=True, help="只生成/更新观众入口说明文档")
@click.pass_context
def report(ctx, scene_filter, type_filter, output_path, report_format, no_audience_entry, audience_entry_only):
    """生成问题报告、资源统计和观众入口说明"""
    working_dir = ctx.obj["working_dir"]

    if audience_entry_only:
        click.echo("正在生成观众入口说明...")
        result = update_audience_entry(
            working_dir=working_dir,
            scene_filter=scene_filter,
            scene_type_filter=type_filter
        )
        click.echo(click.style(f"✓ 观众入口说明已生成: {result}", fg="green"))
    else:
        click.echo("正在生成报告...")
        result = generate_report(
            working_dir=working_dir,
            scene_filter=scene_filter,
            scene_type_filter=type_filter,
            output_path=output_path,
            include_audience_entry=not no_audience_entry,
            format=report_format
        )
        click.echo(click.style(f"✓ 报告已生成: {result}", fg="green"))


@cli.command()
@click.option("--scene", "-s", required=True, help="目标场景名称")
@click.option("--copyright", "copyright_info", required=True, help="版权信息")
@click.option("--resource", "-r", "resource_filename", help="指定资源文件名（不指定则设置场景级版权）")
@click.pass_context
def copyright(ctx, scene, copyright_info, resource_filename):
    """标记版权来源"""
    working_dir = ctx.obj["working_dir"]
    set_copyright(
        working_dir=working_dir,
        scene_name=scene,
        copyright=copyright_info,
        resource_filename=resource_filename
    )
    if resource_filename:
        click.echo(click.style(f"✓ 资源 '{resource_filename}' 版权已设置: {copyright_info}", fg="green"))
    else:
        click.echo(click.style(f"✓ 场景 '{scene}' 版权已设置: {copyright_info}", fg="green"))


def main():
    cli()


if __name__ == "__main__":
    main()
