"""Word 模板填充服务，保留原有调用接口。"""
if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from app.services.word_template import load_context_from_excel, render_word

__all__ = ["fill_word_template", "load_context_from_excel"]


def fill_word_template(excel_path, template_path, output_path, **context_kwargs):
    return render_word(
        excel_path, template_path, output_path, english=False, **context_kwargs,
    )


if __name__ == "__main__":
    # 测试代码
    excel_path = input("请输入Excel文件路径: ").strip()
    template_path = input("请输入模板文件路径: ").strip()
    output_path = input("请输入输出文件路径: ").strip()
    
    try:
        fill_word_template(excel_path, template_path, output_path)
        print(f"填充成功: {output_path}")
    except Exception as e:
        print(f"填充失败: {e}")
