"""QFR-PS-183-07: keep article names and dosages separate in Tables 1–3."""
import re
from collections import defaultdict


def _text(sheet, row, col):
    cell = sheet.cell(row, col)
    value = cell.value
    if value is None:
        for area in sheet.merged_cells.ranges:
            if cell.coordinate in area:
                value = sheet.cell(area.min_row, area.min_col).value
                break
    return "" if value is None else " ".join(str(value).split())


def _column(labels, names):
    for i, label in enumerate(labels, 1):
        if label in names:
            return i
    # 兼容带前缀和单位的旧表头。不能用 dose 子串匹配 Dose Frequency 等列。
    for name in names:
        if name != "dose":
            for i, label in enumerate(labels, 1):
                if name in label:
                    return i
    return None


def _read_design(sheet):
    aliases = (
        ("组别", "group", "groups"),
        ("处理方式", "受试品", "treatment", "testarticle"),
        ("剂量", "dosage", "dose", "dosemg/kg"),
    )
    for row in sheet.iter_rows():
        labels = [re.sub(r"[（）()\s]", "", str(cell.value)).lower() for cell in row]
        columns = [_column(labels, names) for names in aliases]
        if None not in columns and len(set(columns)) == 3:
            first_data_row = row[0].row + 1
            break
    else:
        raise ValueError("实验设计页未找到组别、处理方式和剂量表头")

    groups = defaultdict(list)
    blank_rows = 0
    for row in range(first_data_row, sheet.max_row + 1):
        group, article, dose = (_text(sheet, row, col) for col in columns)
        if not group:
            blank_rows += 1
            if blank_rows >= 2:
                break
            continue
        blank_rows = 0
        if article or dose:
            # Keep pairs aligned even when one treatment in a combination lacks a dose.
            groups[group].append((article or "-", dose or "-"))
    return groups


def add_design_columns(frame, workbook):
    """Match by group rather than row order, without parsing parentheses in names."""
    sheet = next(
        (workbook[name] for name in ("实验设计", "Study Design") if name in workbook.sheetnames),
        None,
    )
    groups = _read_design(sheet) if sheet is not None else {}
    for idx, name in enumerate(("受试品", "剂量")):
        values = {group: "\n".join(pair[idx] for pair in pairs) for group, pairs in groups.items()}
        frame.insert(idx + 1, name, frame["组别"].map(values).fillna("-"))
