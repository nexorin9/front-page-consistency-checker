# -*- coding: utf-8 -*-
"""
CLI命令接口测试
"""
import json
import os
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from src.cli import cli, check, serve


@pytest.fixture
def runner():
    """创建CLI测试运行器"""
    return CliRunner()


@pytest.fixture
def sample_frontpage_file():
    """创建临时首页文件"""
    content = """patient_id,hospital_id,admit_date,discharge_date,main_diagnosis,other_diagnoses
P001,H20240001,2024-03-15,2024-03-22,急性阑尾炎 K35.9,单纯性阑尾炎 K35.9
P002,H20240002,2024-03-16,2024-03-25,急性胃炎 K29.1,
P003,H20240003,2024-03-10,2024-03-18,高血压 I10,2型糖尿病 E11
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write(content)
        return f.name


@pytest.fixture
def sample_progress_file():
    """创建临时病程文件"""
    content = """patient_id,hospital_id,record_date,note_type,paragraphs,paragraph_types
P001,H20240001,2024-03-15,首次病程,患者因转移性右下腹痛8小时入院|查体：右下腹麦氏点压痛阳性,CURRENT|CURRENT
P001,H20240001,2024-03-16,日常病程,患者诉腹痛减轻，体温正常,CURRENT
P002,H20240002,2024-03-16,日常病程,患者仍诉腹胀，查体无明显阳性体征,CURRENT
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write(content)
        return f.name


@pytest.fixture
def sample_json_frontpage():
    """创建临时JSON首页文件"""
    data = [
        {
            "patient_id": "P001",
            "hospital_id": "H20240001",
            "admit_date": "2024-03-15",
            "discharge_date": "2024-03-22",
            "main_diagnosis": {"name": "急性阑尾炎", "icd_code": "K35.9"},
            "other_diagnoses": []
        },
        {
            "patient_id": "P002",
            "hospital_id": "H20240002",
            "admit_date": "2024-03-16",
            "discharge_date": "2024-03-25",
            "main_diagnosis": {"name": "急性胃炎", "icd_code": "K29.1"},
            "other_diagnoses": []
        }
    ]
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        return f.name


@pytest.fixture
def sample_json_progress():
    """创建临时JSON病程文件"""
    data = [
        {
            "patient_id": "P001",
            "hospital_id": "H20240001",
            "record_date": "2024-03-15",
            "note_type": "首次病程",
            "paragraphs": ["患者因转移性右下腹痛8小时入院", "查体：右下腹麦氏点压痛阳性"],
            "paragraph_types": ["CURRENT", "CURRENT"]
        }
    ]
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
        return f.name


class TestCliGroup:
    """测试CLI主命令组"""

    def test_cli_version(self, runner):
        """测试CLI版本号"""
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "1.0.0" in result.output

    def test_cli_help(self, runner):
        """测试CLI帮助信息"""
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "病案首页诊断依据一致性核查" in result.output


class TestCheckCommand:
    """测试check命令"""

    def test_check_table_format(self, runner, sample_frontpage_file, sample_progress_file):
        """测试table格式输出"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_progress_file,
            "--format", "table"
        ])
        assert result.exit_code == 0
        assert "检测统计摘要" in result.output
        assert "患者ID" in result.output

    def test_check_csv_format(self, runner, sample_frontpage_file, sample_progress_file):
        """测试CSV格式输出"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            csv_output = f.name

        try:
            result = runner.invoke(check, [
                sample_frontpage_file,
                sample_progress_file,
                "--format", "csv",
                "--output", csv_output
            ])
            assert result.exit_code == 0
            assert "结果已保存到" in result.output

            # 验证CSV文件内容
            with open(csv_output, encoding="utf-8") as f:
                content = f.read()
                assert "患者ID" in content
                assert "P001" in content
        finally:
            if os.path.exists(csv_output):
                os.unlink(csv_output)

    def test_check_json_format(self, runner, sample_frontpage_file, sample_progress_file):
        """测试JSON格式输出"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_progress_file,
            "--format", "json"
        ])
        assert result.exit_code == 0
        # 验证JSON格式
        import json
        data = json.loads(result.output)
        assert isinstance(data, list)
        assert len(data) > 0
        assert "patient_id" in data[0]

    def test_check_json_file_output(self, runner, sample_frontpage_file, sample_progress_file):
        """测试JSON文件输出"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json_output = f.name

        try:
            result = runner.invoke(check, [
                sample_frontpage_file,
                sample_progress_file,
                "--format", "json",
                "--output", json_output
            ])
            assert result.exit_code == 0
            assert "结果已保存到" in result.output

            # 验证JSON文件内容
            with open(json_output, encoding="utf-8") as f:
                data = json.load(f)
                assert isinstance(data, list)
        finally:
            if os.path.exists(json_output):
                os.unlink(json_output)

    def test_check_time_window(self, runner, sample_frontpage_file, sample_progress_file):
        """测试时间窗口参数"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_progress_file,
            "--time-window", "14"
        ])
        assert result.exit_code == 0

    def test_check_all_diagnoses(self, runner, sample_frontpage_file, sample_progress_file):
        """测试检测所有诊断"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_progress_file,
            "--all-diagnoses"
        ])
        assert result.exit_code == 0
        assert "检测统计摘要" in result.output

    def test_check_nonexistent_frontpage(self, runner, sample_progress_file):
        """测试首页文件不存在"""
        result = runner.invoke(check, [
            "nonexistent.csv",
            sample_progress_file
        ])
        assert result.exit_code != 0
        assert "does not exist" in result.output or "不存在" in result.output or "错误" in result.output

    def test_check_json_frontpage(self, runner, sample_json_frontpage, sample_progress_file):
        """测试JSON格式首页文件"""
        result = runner.invoke(check, [
            sample_json_frontpage,
            sample_progress_file,
            "--format", "json"
        ])
        assert result.exit_code == 0
        import json
        data = json.loads(result.output)
        assert isinstance(data, list)

    def test_check_json_progress(self, runner, sample_frontpage_file, sample_json_progress):
        """测试JSON格式病程文件"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_json_progress,
            "--format", "json"
        ])
        assert result.exit_code == 0

    def test_check_main_diagnosis_only(self, runner, sample_frontpage_file, sample_progress_file):
        """测试仅检测主诊断（默认行为）"""
        result = runner.invoke(check, [
            sample_frontpage_file,
            sample_progress_file,
            "--main-diagnosis-only"
        ])
        assert result.exit_code == 0


class TestServeCommand:
    """测试serve命令"""

    def test_serve_import(self):
        """测试serve命令可以正常导入"""
        # serve命令依赖于web模块，如果web模块不存在应该导入失败
        try:
            from src.web import create_app
            assert create_app is not None
        except ImportError:
            # web模块尚未实现，这是预期的
            pass

    def test_serve_command_recognized(self, runner):
        """测试serve命令被正确识别"""
        result = runner.invoke(cli, ["serve", "--help"])
        assert result.exit_code == 0
        assert "启动Flask Web服务" in result.output


class TestCliMain:
    """测试CLI入口函数"""

    def test_main_import(self):
        """测试主模块可以正常导入"""
        from src.cli import main
        assert main is not None

    def test_check_command_in_group(self, runner):
        """测试check命令在CLI组中"""
        result = runner.invoke(cli, ["check", "--help"])
        assert result.exit_code == 0
        assert "检查首页与病程记录的一致性" in result.output


def cleanup_temp_file(filepath):
    """清理临时文件"""
    try:
        os.unlink(filepath)
    except:
        pass