# -*- coding: utf-8 -*-
"""
性能基准测试：测量100条记录的检测耗时
"""
import json
import sys
import time
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models import FrontPageParser, ProgressNoteParser
from src.engine import ConsistencyChecker


def load_dataset(filepath):
    """加载数据集"""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def benchmark_single_file_parsing(dataset_path):
    """基准测试：单文件解析性能"""
    print(f"\n{'='*60}")
    print("基准测试：单文件解析性能")
    print(f"{'='*60}")

    # 分离首页和病程
    with open(dataset_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    frontpage_list = []
    progress_notes_dict = {}

    for record in data:
        # 构造首页记录
        from src.models import DiagnosisInfo

        main_diag_str = record["main_diagnosis"]
        parts = main_diag_str.rsplit(" ", 1)
        if len(parts) == 2 and parts[1][0].isupper():
            main_diag = DiagnosisInfo(name=parts[0], icd_code=parts[1])
        else:
            main_diag = DiagnosisInfo(name=main_diag_str)

        from datetime import datetime
        from src.models import FrontPageRecord

        frontpage = FrontPageRecord(
            patient_id=record["patient_id"],
            hospital_id=record["hospital_id"],
            admit_date=datetime.strptime(record["admit_date"], "%Y-%m-%d"),
            discharge_date=datetime.strptime(record["discharge_date"], "%Y-%m-%d"),
            main_diagnosis=main_diag,
            other_diagnoses=[]
        )
        frontpage_list.append(frontpage)

        # 构造病程记录
        from src.models import ProgressNoteRecord, NoteType

        notes = []
        for note_data in record["progress_notes"]:
            record_date = datetime.strptime(note_data["record_date"], "%Y-%m-%d")

            # 解析 note_type
            note_type_str = note_data["note_type"]
            if "首次" in note_type_str:
                note_type = NoteType.FIRST
            elif "上级" in note_type_str or "查房" in note_type_str:
                note_type = NoteType.SUPERVISOR
            else:
                note_type = NoteType.DAILY

            note = ProgressNoteRecord(
                patient_id=note_data["patient_id"],
                hospital_id=note_data["hospital_id"],
                record_date=record_date,
                note_type=note_type,
                paragraphs=note_data["paragraphs"],
                paragraph_types=note_data["paragraph_types"]
            )
            notes.append(note)

        progress_notes_dict[record["patient_id"]] = notes

    print(f"加载了 {len(frontpage_list)} 条首页记录")
    print(f"加载了 {len(progress_notes_dict)} 个患者的病程记录")

    return frontpage_list, progress_notes_dict


def benchmark_checker(frontpage_list, progress_notes_dict):
    """基准测试：检测器性能"""
    print(f"\n{'='*60}")
    print("基准测试：检测器性能")
    print(f"{'='*60}")

    checker = ConsistencyChecker(time_window_days=7)

    # 预热
    print("预热...")
    _ = checker.check_batch(frontpage_list[:10], progress_notes_dict)

    # 正式测试
    print("开始计时...")
    start_time = time.time()
    results = checker.check_batch(frontpage_list, progress_notes_dict)
    end_time = time.time()

    elapsed = end_time - start_time
    print(f"\n检测完成！")
    print(f"总记录数: {len(frontpage_list)}")
    print(f"耗时: {elapsed:.3f} 秒")
    print(f"平均每条: {elapsed/len(frontpage_list)*1000:.2f} 毫秒")

    # 统计结果
    has_evidence = sum(1 for r in results if r.result == "有依据")
    suspicious = sum(1 for r in results if r.result == "可疑无依据")
    skipped = sum(1 for r in results if r.result == "非疾病诊断-跳过")

    print(f"\n检测结果统计:")
    print(f"  有依据: {has_evidence}")
    print(f"  可疑无依据: {suspicious}")
    print(f"  非疾病诊断-跳过: {skipped}")

    # 性能判断
    if elapsed < 30:
        print(f"\n[PASS] 性能达标！耗时 {elapsed:.3f}s < 30s")
    else:
        print(f"\n[FAIL] 性能不达标！耗时 {elapsed:.3f}s >= 30s")
        print("建议优化：")
        print("  1. 使用 pandas vectorized 操作优化批量读取")
        print("  2. 使用预编译正则表达式")
        print("  3. 减少字符串拼接")

    return elapsed, results


def main():
    dataset_path = project_root / "data" / "large_sample_dataset.json"

    if not dataset_path.exists():
        print(f"错误：找不到数据集文件 {dataset_path}")
        print("请先运行 python data/generate_large_dataset.py 生成数据")
        sys.exit(1)

    print(f"使用数据集: {dataset_path}")

    # 加载数据
    frontpage_list, progress_notes_dict = benchmark_single_file_parsing(dataset_path)

    # 运行检测
    elapsed, results = benchmark_checker(frontpage_list, progress_notes_dict)

    return elapsed


if __name__ == "__main__":
    main()