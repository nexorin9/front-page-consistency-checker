# -*- coding: utf-8 -*-
"""
Flask Web服务模块（Task 12实现，Task 19扩展历史记录查询）
"""
from flask import Flask, request, jsonify, render_template, g
import os
import sqlite3
import json
from pathlib import Path
from datetime import datetime

from .engine import ConsistencyChecker
from .formatter import format_ledger, format_summary, to_ledger_dataframe
from .models import FrontPageParser, ProgressNoteParser

# 数据库路径
DB_PATH = Path(__file__).parent.parent / "data" / "ledger.db"


def get_db():
    """获取数据库连接（每次请求独立）"""
    if "db" not in g:
        g.db = sqlite3.connect(str(DB_PATH))
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    """关闭数据库连接"""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """初始化数据库表"""
    os.makedirs(DB_PATH.parent, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    # 检测记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS check_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            hospital_id TEXT,
            admit_date TEXT,
            main_diagnosis TEXT,
            icd_code TEXT,
            result TEXT,
            hit_keywords TEXT,
            evidence_summary TEXT,
            note_dates TEXT,
            skip_reason TEXT,
            other_diagnoses TEXT,
            checked_at TEXT NOT NULL,
            frontpage_file TEXT,
            progress_file TEXT
        )
    """)
    # 汇总表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS check_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            total INTEGER,
            has_evidence INTEGER,
            suspicious INTEGER,
            skipped INTEGER,
            checked_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_check_results(results, frontpage_file=None, progress_file=None):
    """保存检测结果到数据库"""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # 保存每条检测记录
    for r in results:
        other_diagnoses_json = json.dumps(r.other_diagnosis_results, ensure_ascii=False) if r.other_diagnosis_results else ""
        cursor.execute("""
            INSERT INTO check_records (
                patient_id, hospital_id, admit_date, main_diagnosis, icd_code,
                result, hit_keywords, evidence_summary, note_dates, skip_reason,
                other_diagnoses, checked_at, frontpage_file, progress_file
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            r.patient_id, r.hospital_id, r.admit_date,
            r.main_diagnosis.name if r.main_diagnosis else "",
            r.main_diagnosis.icd_code if r.main_diagnosis else "",
            r.result, ";".join(r.hit_keywords) if r.hit_keywords else "",
            r.evidence_summary, ";".join(r.note_dates) if r.note_dates else "",
            r.skip_reason or "", other_diagnoses_json,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            frontpage_file or "", progress_file or ""
        ))

    # 保存汇总
    summary = {
        "total": len(results),
        "has_evidence": sum(1 for r in results if r.result == "有依据"),
        "suspicious": sum(1 for r in results if r.result == "可疑无依据"),
        "skipped": sum(1 for r in results if r.result == "非疾病诊断-跳过")
    }
    cursor.execute("""
        INSERT INTO check_summaries (total, has_evidence, suspicious, skipped, checked_at)
        VALUES (?, ?, ?, ?, ?)
    """, (summary["total"], summary["has_evidence"], summary["suspicious"],
          summary["skipped"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()
    return summary


def create_app():
    """创建Flask应用"""
    app = Flask(__name__,
                template_folder="../templates",
                static_folder="../static")
    app.secret_key = "front-page-consistency-checker-secret-key"
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB

    # 注册teardown
    app.teardown_appcontext(close_db)

    # 初始化数据库
    init_db()

    @app.route("/")
    def index():
        """首页：文件上传表单"""
        return render_template("index.html")

    @app.route("/check", methods=["POST"])
    def check():
        """处理文件上传并返回检测结果"""
        # 获取上传的文件
        frontpage_file = request.files.get("frontpage")
        progress_file = request.files.get("progress")

        if not frontpage_file or not progress_file:
            return jsonify({"error": "请上传首页文件和病程文件"}), 400

        # 获取时间窗口参数
        time_window = int(request.form.get("time_window", 7))

        # 保存上传的文件到临时位置
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as f:
            frontpage_path = f.name
            frontpage_file.save(frontpage_path)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as f:
            progress_path = f.name
            progress_file.save(progress_path)

        try:
            # 解析文件
            frontpage_parser = FrontPageParser()
            frontpage_list = frontpage_parser.parse_file(frontpage_path)

            progress_parser = ProgressNoteParser()
            progress_notes_list = progress_parser.parse_file(progress_path)

            # 按患者ID分组
            progress_notes_dict = {}
            for note in progress_notes_list:
                patient_id = note.patient_id
                if patient_id not in progress_notes_dict:
                    progress_notes_dict[patient_id] = []
                progress_notes_dict[patient_id].append(note)

            # 执行检测
            checker = ConsistencyChecker(time_window_days=time_window)
            results = checker.check_batch(frontpage_list, progress_notes_dict)

            # 保存到数据库
            save_check_results(results, frontpage_file.filename, progress_file.filename)

            # 转换为DataFrame便于前端展示
            df = to_ledger_dataframe(results)

            return render_template("results.html",
                                   results=df.to_dict(orient="records"),
                                   summary={
                                       "total": len(results),
                                       "has_evidence": sum(1 for r in results if r.result == "有依据"),
                                       "suspicious": sum(1 for r in results if r.result == "可疑无依据"),
                                       "skipped": sum(1 for r in results if r.result == "非疾病诊断-跳过")
                                   })

        finally:
            # 清理临时文件
            os.unlink(frontpage_path)
            os.unlink(progress_path)

    @app.route("/api/check", methods=["POST"])
    def api_check():
        """JSON API接口"""
        frontpage_file = request.files.get("frontpage")
        progress_file = request.files.get("progress")

        if not frontpage_file or not progress_file:
            return jsonify({"error": "请上传首页文件和病程文件"}), 400

        time_window = int(request.form.get("time_window", 7))

        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as f:
            frontpage_path = f.name
            frontpage_file.save(frontpage_path)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as f:
            progress_path = f.name
            progress_file.save(progress_path)

        try:
            frontpage_parser = FrontPageParser()
            frontpage_list = frontpage_parser.parse_file(frontpage_path)

            progress_parser = ProgressNoteParser()
            progress_notes_list = progress_parser.parse_file(progress_path)

            progress_notes_dict = {}
            for note in progress_notes_list:
                patient_id = note.patient_id
                if patient_id not in progress_notes_dict:
                    progress_notes_dict[patient_id] = []
                progress_notes_dict[patient_id].append(note)

            checker = ConsistencyChecker(time_window_days=time_window)
            results = checker.check_batch(frontpage_list, progress_notes_dict)

            # 保存到数据库
            save_check_results(results, frontpage_file.filename, progress_file.filename)

            from .formatter import format_ledger_json
            return jsonify({"results": format_ledger_json(results)})

        finally:
            os.unlink(frontpage_path)
            os.unlink(progress_path)

    @app.route("/api/history", methods=["GET"])
    def api_history():
        """历史记录查询接口"""
        db = get_db()
        patient_id = request.args.get("patient_id")
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        query = "SELECT * FROM check_records WHERE 1=1"
        params = []

        if patient_id:
            query += " AND patient_id = ?"
            params.append(patient_id)

        if start_date:
            query += " AND checked_at >= ?"
            params.append(start_date + " 00:00:00")

        if end_date:
            query += " AND checked_at <= ?"
            params.append(end_date + " 23:59:59")

        query += " ORDER BY checked_at DESC LIMIT 100"

        cursor = db.execute(query, params)
        rows = cursor.fetchall()

        records = []
        for row in rows:
            record = dict(row)
            # 解析其他诊断JSON
            if record.get("other_diagnoses"):
                try:
                    record["other_diagnoses"] = json.loads(record["other_diagnoses"])
                except:
                    record["other_diagnoses"] = []
            records.append(record)

        return jsonify({"records": records})

    @app.route("/api/export", methods=["GET"])
    def api_export():
        """历史记录导出接口"""
        db = get_db()
        patient_id = request.args.get("patient_id")
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        query = "SELECT * FROM check_records WHERE 1=1"
        params = []

        if patient_id:
            query += " AND patient_id = ?"
            params.append(patient_id)

        if start_date:
            query += " AND checked_at >= ?"
            params.append(start_date + " 00:00:00")

        if end_date:
            query += " AND checked_at <= ?"
            params.append(end_date + " 23:59:59")

        query += " ORDER BY checked_at DESC"

        cursor = db.execute(query, params)
        rows = cursor.fetchall()

        # 生成CSV
        import csv
        import io
        output = io.StringIO()
        writer = csv.writer(output)

        # 写入表头
        headers = ["patient_id", "hospital_id", "admit_date", "main_diagnosis", "icd_code",
                   "result", "hit_keywords", "evidence_summary", "note_dates", "skip_reason",
                   "other_diagnoses", "checked_at", "frontpage_file", "progress_file"]
        writer.writerow(headers)

        # 写入数据
        for row in rows:
            row_dict = dict(row)
            writer.writerow([row_dict.get(h, "") for h in headers])

        output.seek(0)
        return output.getvalue(), 200, {
            "Content-Type": "text/csv",
            "Content-Disposition": "attachment; filename=check_records.csv"
        }

    return app


def main():
    """Web服务入口"""
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)


if __name__ == "__main__":
    main()