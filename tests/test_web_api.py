# -*- coding: utf-8 -*-
"""
Web API tests (Task 19)
"""
import pytest
import json
import os
from pathlib import Path

# 导入父目录的模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.web import create_app, init_db, save_check_results, DB_PATH
from src.engine import ConsistencyChecker, ConsistencyResult
from src.models import DiagnosisInfo


@pytest.fixture
def app():
    """创建测试应用"""
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client(app):
    """测试客户端"""
    return app.test_client()


@pytest.fixture
def clean_db():
    """每次测试前清理数据库"""
    if DB_PATH.exists():
        try:
            os.unlink(DB_PATH)
        except PermissionError:
            import time
            time.sleep(0.1)
            try:
                os.unlink(DB_PATH)
            except:
                pass
    init_db()
    yield
    # 清理时不强制删除，避免Windows锁定问题
    pass


def make_dummy_results():
    """创建模拟检测结果用于测试保存功能"""
    results = []
    # 有依据的结果
    r1 = ConsistencyResult(
        patient_id="P001",
        hospital_id="H001",
        admit_date="2024-01-01",
        main_diagnosis=DiagnosisInfo(name="急性阑尾炎", icd_code="K35.9"),
        result="有依据",
        hit_keywords=["阑尾", "右下腹"],
        evidence_summary="首次病程记录描述...",
        note_dates=["2024-01-01"],
        skip_reason=None,
        other_diagnosis_results=None
    )
    results.append(r1)

    # 可疑无依据的结果
    r2 = ConsistencyResult(
        patient_id="P002",
        hospital_id="H002",
        admit_date="2024-01-02",
        main_diagnosis=DiagnosisInfo(name="急性胃炎", icd_code="K29.5"),
        result="可疑无依据",
        hit_keywords=[],
        evidence_summary="",
        note_dates=[],
        skip_reason=None,
        other_diagnosis_results=None
    )
    results.append(r2)

    return results


def test_init_db(clean_db):
    """测试数据库初始化"""
    assert DB_PATH.exists()


def test_save_and_query_results(clean_db):
    """测试保存和查询结果"""
    results = make_dummy_results()
    summary = save_check_results(results, "frontpage.csv", "progress.csv")

    assert summary["total"] == 2
    assert summary["has_evidence"] == 1
    assert summary["suspicious"] == 1
    assert summary["skipped"] == 0


def test_api_history_no_params(client, clean_db):
    """测试历史记录查询（无参数）"""
    results = make_dummy_results()
    save_check_results(results)

    response = client.get("/api/history")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert "records" in data
    assert len(data["records"]) == 2


def test_api_history_by_patient(client, clean_db):
    """测试按患者ID查询"""
    results = make_dummy_results()
    save_check_results(results)

    response = client.get("/api/history?patient_id=P001")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data["records"]) == 1
    assert data["records"][0]["patient_id"] == "P001"


def test_api_history_by_date_range(client, clean_db):
    """测试按日期范围查询"""
    results = make_dummy_results()
    save_check_results(results)

    # 使用今天的日期（数据库中的checked_at是当天）
    from datetime import date
    today = date.today().strftime("%Y-%m-%d")

    response = client.get(f"/api/history?start_date={today}&end_date={today}")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data["records"]) == 2


def test_api_history_combined_filters(client, clean_db):
    """测试组合条件查询"""
    results = make_dummy_results()
    save_check_results(results)

    response = client.get("/api/history?patient_id=P002&start_date=2024-01-01")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data["records"]) == 1
    assert data["records"][0]["patient_id"] == "P002"


def test_api_export_no_records(client, clean_db):
    """测试导出空记录"""
    response = client.get("/api/export")
    # 应该返回200但无数据
    assert response.status_code == 200


def test_api_export_with_records(client, clean_db):
    """测试导出有记录"""
    results = make_dummy_results()
    save_check_results(results)

    response = client.get("/api/export")
    assert response.status_code == 200
    assert "text/csv" in response.content_type
    data = response.data.decode("utf-8")
    assert "P001" in data
    assert "P002" in data


def test_api_export_with_filters(client, clean_db):
    """测试带过滤条件的导出"""
    results = make_dummy_results()
    save_check_results(results)

    response = client.get("/api/export?patient_id=P001")
    assert response.status_code == 200
    data = response.data.decode("utf-8")
    # 只有P001的记录
    lines = data.strip().split("\n")
    assert len(lines) == 2  # 1个header + 1条记录


def test_flask_app_creation():
    """测试Flask应用创建"""
    app = create_app()
    assert app is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])