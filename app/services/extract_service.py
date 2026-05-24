import os

import fitz

from app.constants import ALLOWED_EXTENSIONS
from app.services.ocr_service import extract_text_using_easyocr


def get_file_type(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    return ALLOWED_EXTENSIONS.get(ext, "text")


def extract_pdf_text(file_path: str) -> str:
    text = ""
    pdf = fitz.open(file_path)
    for page in pdf:
        text += page.get_text()
    pdf.close()

    if len(text.strip()) < 50:
        text = extract_text_using_easyocr(file_path)

    return text


def extract_plain_text(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
        return file.read()


def extract_text(file_path: str) -> str:
    file_type = get_file_type(file_path)

    if file_type == "pdf":
        return extract_pdf_text(file_path)

    return extract_plain_text(file_path)
