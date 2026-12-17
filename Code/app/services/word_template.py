"""中英文肿瘤方案和报告共用的 Excel → Word 渲染入口。"""
from pathlib import Path

import pandas as pd
from docxtpl import DocxTemplate
from jinja2 import Undefined
from jinja2.sandbox import SandboxedEnvironment


BASE_SHEETS = {"products": "受试品信息", "dose_rows": "给药方案"}
RESULT_SHEETS = ("form_7_1", "form_7_2", "form_7_3")
PHOTO_TYPES = ("mouse", "tumor", "anatomy", "organ")


class MissingField(Undefined):
    def __str__(self):
        return f"【待填写：{self._undefined_name}】"


class MissingEnglishField(Undefined):
    def __str__(self):
        return "[To complete]"


def load_context_from_excel(
    excel_path, sheet_name="明细", key_col="字段名", val_col="字段值",
    keep_types=True, na_as_empty=True,
):
    df = pd.read_excel(excel_path, sheet_name=sheet_name, dtype=object)
    if key_col not in df or val_col not in df:
        raise ValueError(f"Excel 需要包含列：{key_col} / {val_col}")
    context = {}
    for key, value in zip(df[key_col], df[val_col]):
        if pd.isna(key) or not str(key).strip():
            continue
        if pd.isna(value):
            value = "" if na_as_empty else None
        elif not keep_types:
            value = str(value).strip()
        context[str(key).strip()] = value
    return context


def _rows(book, sheet):
    if sheet not in book.sheet_names:
        return []
    # 保留以文本记录的货号、批号前导零，不把缺表以外的读取错误当作空数据。
    frame = book.parse(sheet, dtype=object, keep_default_na=False)
    frame.columns = [str(col).strip() for col in frame.columns]
    return frame.to_dict(orient="records")


def render_word(
    excel_path, template_path, output_path, *, english=False, photo_loader=None,
    experiment_id=None, photo_dir=None, **context_kwargs,
):
    report = photo_loader is not None
    doc = DocxTemplate(str(template_path))
    # 业务方提供的手填稿也能被 docxtpl 原样保存，必须在输出前拦截。
    required = {"项目名称", "项目编号", "实验编号", *BASE_SHEETS}
    if report:
        required.update(RESULT_SHEETS, PHOTO_TYPES)
    missing = required - doc.get_undeclared_template_variables()
    if missing:
        raise ValueError(f"Word 模板缺少自动填充标记：{', '.join(sorted(missing))}")

    with pd.ExcelFile(excel_path) as book:
        context = load_context_from_excel(book, **context_kwargs)
        for key, sheet in BASE_SHEETS.items():
            context[key] = _rows(book, sheet)
        if report:
            for sheet in RESULT_SHEETS:
                context[sheet] = _rows(book, sheet)

    if report:
        if experiment_id:
            context["experiment_id"] = experiment_id
        for folder in PHOTO_TYPES:
            context[folder] = (
                photo_loader(Path(photo_dir) / experiment_id / folder, doc)
                if experiment_id and photo_dir else []
            )

    env = SandboxedEnvironment(
        undefined=MissingEnglishField if english else MissingField, autoescape=True,
    )
    doc.render(context, jinja_env=env)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return output_path
