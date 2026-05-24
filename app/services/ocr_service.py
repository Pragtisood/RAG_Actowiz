import fitz
import easyocr
import numpy as np
from PIL import Image


# -----------------------------------------
# Initialize EasyOCR
# -----------------------------------------

reader = easyocr.Reader(['en'])


# -----------------------------------------
# OCR Extraction Function
# -----------------------------------------

def extract_text_using_easyocr(file_path):

    full_text = ""

    # Open PDF
    pdf_document = fitz.open(file_path)

    for page_number in range(len(pdf_document)):
        print(f"OCR Processing Page {page_number + 1}")
        page = pdf_document[page_number]
        pix = page.get_pixmap()
        img = Image.frombytes(
            "RGB",
            [pix.width, pix.height],
            pix.samples
        )
        img_array = np.array(img)
        results = reader.readtext(
            img_array,
            detail=0
        )

        page_text = " ".join(results)
        full_text += page_text + "\n"
        
    return full_text