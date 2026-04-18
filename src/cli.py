# -*- coding: utf-8 -*-
"""
命令行接口：使用Click实现CLI命令，支持病案首页诊断依据一致性核查
"""
import sys
from pathlib import Path

import click

from .engine import ConsistencyChecker
from .formatter import format_ledger, format_ledger_csv, format_ledger_json, format_summary, to_ledger_dataframe
from .models import FrontPageParser, ProgressNoteParser


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """病案首页诊断依据一致性核查工具

    比对病案首页主要诊断与病程记录文本，枚举「首页写了诊断但病程7天内未见支撑依据」的可疑案例。
    """
    pass


@cli.command()
@click.argument("frontpage_file", type=click.Path(exists=True))
@click.argument("progress_file", type=click.Path(exists=True))
@click.option(
    "--output", "-o",
    type=click.Path(),
    default=None,
    help="输出文件路径（不指定则输出到stdout）"
)
@click.option(
    "--format", "-f",
    type=click.Choice(["csv", "json", "table"]),
    default="table",
    help="输出格式：csv、json或table（默认table）"
)
@click.option(
    "--time-window", "-t",
    type=int,
    default=7,
    help="病程检索时间窗口（天），默认7天"
)
@click.option(
    "--all-diagnoses/--main-diagnosis-only",
    default=False,
    help="检测主诊断+其他诊断（默认仅主诊断）"
)
def check(frontpage_file, progress_file, output, format, time_window, all_diagnoses):
    """检查首页与病程记录的一致性

    FRONTPAGE_FILE: 病案首页文件（CSV/Excel/JSON）

    PROGRESS_FILE: 病程记录文件（CSV/Excel/JSON）
    """
    try:
        # 解析首页文件
        frontpage_parser = FrontPageParser()
        frontpage_list = frontpage_parser.parse_file(frontpage_file)

        if not frontpage_list:
            click.echo("错误：首页文件中未找到有效记录", err=True)
            sys.exit(1)

        # 解析病程记录文件
        progress_parser = ProgressNoteParser()
        progress_notes_list = progress_parser.parse_file(progress_file)

        # 按患者ID分组病程记录
        progress_notes_dict = {}
        for note in progress_notes_list:
            patient_id = note.patient_id
            if patient_id not in progress_notes_dict:
                progress_notes_dict[patient_id] = []
            progress_notes_dict[patient_id].append(note)

        # 执行一致性检测
        checker = ConsistencyChecker(time_window_days=time_window)

        if all_diagnoses:
            results = []
            for frontpage in frontpage_list:
                result = checker.check_all_diagnoses_consistency(
                    frontpage,
                    progress_notes_dict.get(frontpage.patient_id, [])
                )
                results.append(result)
        else:
            results = checker.check_batch(
                frontpage_list,
                progress_notes_dict
            )

        # 输出结果
        if format == "table":
            output_text = format_summary(results) + "\n\n" + format_ledger(results)
        elif format == "csv":
            output_text = format_ledger_csv(results)
        else:  # json
            output_text = format_ledger_json(results)

        if output:
            output_path = Path(output)
            output_path.write_text(output_text, encoding="utf-8")
            click.echo(f"结果已保存到: {output_path}")
        else:
            click.echo(output_text)

    except Exception as e:
        click.echo(f"错误：{e}", err=True)
        sys.exit(1)


@cli.command()
@click.option("--port", "-p", type=int, default=5000, help="Web服务端口（默认5000）")
@click.option("--host", "-h", default="127.0.0.1", help="Web服务地址（默认127.0.0.1）")
@click.option("--debug/--no-debug", default=False, help="开启调试模式")
def serve(port, host, debug):
    """启动Flask Web服务"""
    try:
        from .web import create_app
        app = create_app()
        click.echo(f"启动Web服务：http://{host}:{port}")
        app.run(host=host, port=port, debug=debug)
    except ImportError as e:
        click.echo(f"错误：无法导入Web模块（{e}），请确保已安装flask）", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"错误：{e}", err=True)
        sys.exit(1)


def main():
    """CLI入口函数"""
    cli()


if __name__ == "__main__":
    main()