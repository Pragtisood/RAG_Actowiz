from langchain_text_splitters import RecursiveCharacterTextSplitter

CODE_SEPARATORS = ["\nclass ", "\ndef ", "\n\n", "\n", " ", ""]
DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]


def chunk_text(text: str, file_type: str = "text", chunk_size: int = 500) -> list[str]:
    separators = CODE_SEPARATORS if file_type == "code" else DEFAULT_SEPARATORS

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=100,
        separators=separators,
    )

    return splitter.split_text(text)
