"""Offline contract tests for the four production Word templates."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docx import Document
from openpyxl import Workbook, load_workbook
from PIL import Image

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))
from app.services.project_plan.tumor.chinese import fill_word_service as plan_zh
from app.services.project_plan.tumor.english import fill_word_service as plan_en
from app.services.project_report.tumor.chinese import fill_word as report_zh
from app.services.project_report.tumor.english import fill_word as report_en
from app.services.project_report.tumor.english.Excel_extract import form_7_1, form_7_2, form_7_3


TEMPLATES = CODE / "docs" / "templates"
CASES = (
    (plan_zh, "project_plan/Mode1.docx", "QFR-PS-186-09"),
    (plan_en, "project_plan/English Tumor.docx", "QFR-PS-182-08"),
    (report_zh, "project_report/Mode2.docx", "QFR-PS-185-08"),
    (report_en, "project_report/Tumor_enligsh.docx", "QFR-PS-183-07"),
)
PHOTO_TYPES = ("mouse", "tumor", "anatomy", "organ")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BASE = (
    "项目名称 项目目的 负责人 负责人邮箱 委托单位负责人 体内实验负责人 客户名称 开始日期 结束日期 "
    "动物品系 动物名称 性别 体重范围 鼠龄 订购数量 入组数量 组数 每组数量 细胞名称 分组条件 注释b"
)
REPORT = (
    "质量控制负责人 项目开展日期 项目结束日期 实验动物品系 实验动物来源 动物生产许可证号 动物质量合格证号 "
    "组内受试品明细串 给药信息汇总 实际分组时肿瘤体积 对照组平均肿瘤体积 受试组肿瘤体积 TGITV组合 TGITW组合"
)


def make_detail(path, with_rows):
    book = Workbook()
    sheet = book.active
    sheet.title = "明细"
    sheet.append(["字段名", "字段值"])
    for key in (BASE + " " + REPORT).split():
        sheet.append([key, f"test-{key}"])
    for key, value in {"项目编号": "TEST-007", "实验编号": "TEST-00701", "项目名称": "A & B <test>",
                       "实验终点天": 47, "结束天": 39}.items():
        sheet.append([key, value])
    if with_rows:
        products = book.create_sheet("受试品信息")
        products.append("名称 代号 货号 批号 生产日期 有效期 供货单位 生产单位 性状 浓度 规格 贮存条件".split())
        dose = book.create_sheet("给药方案")
        dose.append("组别 受试品 动物只数 剂量 给药途径 给药频率 给药次数".split())
        for i in (1, 2):
            products.append([f"Product{i}", f"Code{i}", f"000{i}", f"Lot{i}"] + ["-"] * 8)
            dose.append([f"G{i}", f"DoseRow{i}", "-", i, "-", "-", "-"])
        for i in (1, 2, 3):
            form = book.create_sheet(f"form_7_{i}")
            form.append("组别 受试品 剂量 分组天均值 结束天均值 P值 差值 TGITV 肿瘤清除比例 瘤重 TGITW".split())
            for group in ("G1", "G2"):
                form.append([group, f"Article({i})", f"Level{i}", "Start", "End", "<0.01", "+1",
                             "TV", "CR", "Weight", "TW"])
    book.save(path)


def make_photos(folder):
    for category in PHOTO_TYPES:
        dest = folder / "TEST-00701" / category
        dest.mkdir(parents=True)
        for i in range(3):
            Image.new("RGB", (8, 8), (i, 25, 50)).save(dest / f"G2-{category}-{i}-20260103.png")


class TemplateTests(unittest.TestCase):
    def test_all_templates(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_photos(root)
            for full in (True, False):
                source = root / "detail.xlsx"
                make_detail(source, full)
                for service, filename, edition in CASES:
                    with self.subTest(edition=edition, full=full):
                        kwargs = {}
                        if full and service in (report_en, report_zh):
                            kwargs = {"experiment_id": "TEST-00701", "photo_dir": root}
                        result = service.fill_word_template(
                            source, TEMPLATES / filename, root / "out" / f"{edition}.docx", **kwargs,
                        )
                        self.check_document(result, edition, service, full)

    def check_document(self, path, edition, service, full):
        report = service in (report_zh, report_en)
        en = service in (report_en, plan_en)
        with ZipFile(path) as package:
            self.assertIsNone(package.testzip())
            self.assertFalse(any("embeddings/" in n for n in package.namelist()))
            body = ET.fromstring(package.read("word/document.xml"))
            footer = ET.fromstring(package.read("word/footer1.xml"))
        text = "".join(t.text or "" for t in body.iter(W + "t"))
        foot = "".join(t.text or "" for t in footer.iter(W + "t"))
        self.assertIn(edition, foot)
        self.assertIn("TEST-007", foot)
        self.assertEqual(len(list(footer.iter(W + "instrText"))), 2)
        self.assertGreaterEqual(text.count("A & B <test>"), 2)
        self.assertIn("TEST-00701", text)
        self.assertIn("Protocol modification and deviation" if en else "方案变更和偏离", text)
        for sample in ("{{", "{%", "26P", "ABL Bio", "hIgG", "80044", "225562", "MC38", "Methods: Methods:"):
            self.assertNotIn(sample, text + foot, sample)
        doc = Document(path)
        self.assertEqual(len(doc.inline_shapes), 12 if report and full else 0)
        self.assertEqual(text.count("DoseRow"), 2 if full else 0)
        if full:
            products = [t for t in doc.tables if t.cell(0, 1).text.startswith("Product")]
            self.assertEqual(len(products), 2)
            for i in (1, 2):
                self.assertEqual(text.count(f"Product{i}"), 2)
                self.assertEqual(products[i - 1].cell(6, 1).text, f"000{i}")
                self.assertEqual(products[i - 1].cell(7, 1).text, f"Lot{i}")
        else:
            self.assertNotIn("Product1", text)
            self.assertIn("[To complete]" if en else "【待填写】", text)
        if not report:
            return
        self.assertIn("Survival curve" if en else "生存期结果", text)
        self.assertIn("Day 47" if en else "第47天", text)
        self.assertIn("Day 39" if en else "第39天", text)
        self.assertEqual(text.count("Article("), 6 if full else 0)
        if full:
            for folder in PHOTO_TYPES:
                self.assertIn(f"{folder}-2-2026.01.03", text)
            rows = [[cell.text for cell in table.rows[-1].cells] for table in doc.tables]
            for i, values in enumerate((["Start", "End", "<0.01", "+1"],
                                        ["Start", "End", "TV", "<0.01", "CR"],
                                        ["Weight", "TW", "<0.01"]), 1):
                expected = ["G2", f"Article({i})"] + ([f"Level{i}"] if en else []) + values
                self.assertIn(expected, rows)

    def test_handwritten_template_is_rejected_before_save(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "template.docx"
            out = Path(tmp) / "out.docx"
            doc = Document()
            doc.add_paragraph("Study No.: 26P")
            doc.save(path)
            with self.assertRaisesRegex(ValueError, "自动填充标记"):
                report_en.fill_word_template("unused.xlsx", path, out)
            self.assertFalse(out.exists())

    def test_english_design_columns_reach_all_result_sheets(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.xlsx"
            out = Path(tmp) / "detail.xlsx"
            make_detail(out, False)
            wb = Workbook()
            design = wb.active
            design.title = "Study Design"
            design.append(["Groups", "Treatment", "Dose Frequency", "Dosages (mg/kg)"])
            design.append(["G2", "Sample(A)", "Other", 0])
            design.append([None, "Sample(B)", "Other", None])
            design.merge_cells("A2:A3")
            design.append(["G1", "Control", "Other", "-"])
            sheet = wb.create_sheet("Study Data")
            record = wb.create_sheet("Sample Collection Record")
            record.append(["Groups", None, None, "Tumor"])
            for title in ("Animal Weight (g)", "Animal Tumor Volume (mm3)"):
                sheet.append([title, None, "Days Post Grouping"])
                sheet.append([None, None, 0, 39])
                for group in ("G1", "G2"):
                    sheet.append([group, "Sample", 1, 2])
                    sheet.append([None, "Average", 1, 2])
                    sheet.append([None, "Standard Error of the Mean", 0, 0])
                sheet.append([])
            sheet.append([None, None, None, None, None, "End"])
            for group in ("G1", "G2"):
                record.append([group, "Sample", 1])
                record.append([None, "Average", 1])
                record.append([None, "Standard Error of the Mean", 0])
            wb.save(source)
            for module, extract, args in (
                (form_7_1, form_7_1.extract_weight_for_word, [39]),
                (form_7_2, form_7_2.extract_tumor_volume_for_word, [39]),
                (form_7_3, form_7_3.extract_table, []),
            ):
                with patch.object(module, "calculate_dunnett_json", return_value=[]):
                    self.assertTrue(extract(source, out, *args))
            result = load_workbook(out)
            for i in (1, 2, 3):
                header, first, second = result[f"form_7_{i}"].values
                self.assertEqual(header[:3], ("组别", "受试品", "剂量"))
                self.assertEqual(first[:3], ("G1", "Control", "-"))
                self.assertEqual(second[:3], ("G2", "Sample(A)\nSample(B)", "0\n-"))
            result.close()

            doc = Document(report_en.fill_word_template(
                out, TEMPLATES / "project_report/Tumor_enligsh.docx", Path(tmp) / "report.docx",
            ))
            rows = [[c.text for c in t.rows[-1].cells] for t in doc.tables]
            paired = ["G2", "Sample(A)\nSample(B)", "0\n-"]
            self.assertEqual(sum(row[:3] == paired for row in rows), 3)
