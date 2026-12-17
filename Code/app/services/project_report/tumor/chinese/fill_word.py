"""Word 模板填充服务，保留原有调用接口。"""
from app.services.word_template import load_context_from_excel, render_word
from .reloading import process_image_data

__all__ = ["fill_word_template", "load_context_from_excel"]


def fill_word_template(excel_path, template_path, output_path, experiment_id=None, photo_dir=None):
    return render_word(
        excel_path, template_path, output_path, english=False,
        photo_loader=process_image_data, experiment_id=experiment_id, photo_dir=photo_dir,
    )
