from dataclasses import dataclass, field
from io import BytesIO
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

DOCLING_IMPORT_ERROR: Optional[Exception] = None

try:
    from docling.datamodel.base_models import ConversionStatus, DocumentStream, InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.transforms.chunker import HierarchicalChunker

    DOCLING_AVAILABLE = True
except Exception as exc:  # pragma: no cover - import depends on optional dependency
    DOCLING_AVAILABLE = False
    DOCLING_IMPORT_ERROR = exc


@dataclass
class DoclingParseResult:
    raw_text: str
    markdown: str
    chunks: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class DoclingService:
    """Thin wrapper around Docling conversion + chunking."""

    MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024
    MAX_NUM_PAGES = 100

    if DOCLING_AVAILABLE:
        MIME_TO_FORMAT: Dict[str, "InputFormat"] = {
            "application/pdf": InputFormat.PDF,
            "image/png": InputFormat.IMAGE,
            "image/jpeg": InputFormat.IMAGE,
            "image/jpg": InputFormat.IMAGE,
            "image/tiff": InputFormat.IMAGE,
            "image/bmp": InputFormat.IMAGE,
            "image/webp": InputFormat.IMAGE,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": InputFormat.DOCX,
            "application/vnd.openxmlformats-officedocument.presentationml.presentation": InputFormat.PPTX,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": InputFormat.XLSX,
            "text/html": InputFormat.HTML,
            "text/markdown": InputFormat.MD,
            "text/csv": InputFormat.CSV,
        }

        SUFFIX_TO_FORMAT: Dict[str, "InputFormat"] = {
            ".pdf": InputFormat.PDF,
            ".png": InputFormat.IMAGE,
            ".jpg": InputFormat.IMAGE,
            ".jpeg": InputFormat.IMAGE,
            ".tif": InputFormat.IMAGE,
            ".tiff": InputFormat.IMAGE,
            ".bmp": InputFormat.IMAGE,
            ".webp": InputFormat.IMAGE,
            ".docx": InputFormat.DOCX,
            ".pptx": InputFormat.PPTX,
            ".xlsx": InputFormat.XLSX,
            ".html": InputFormat.HTML,
            ".htm": InputFormat.HTML,
            ".md": InputFormat.MD,
            ".markdown": InputFormat.MD,
            ".csv": InputFormat.CSV,
        }
    else:
        MIME_TO_FORMAT = {}
        SUFFIX_TO_FORMAT = {}

    def __init__(self):
        self._converter: Optional["DocumentConverter"] = None
        self._chunker: Optional["HierarchicalChunker"] = None

    @property
    def is_available(self) -> bool:
        return DOCLING_AVAILABLE

    def supports(self, file_name: str, file_type: str) -> bool:
        if not self.is_available:
            return False
        return self._detect_input_format(file_name=file_name, file_type=file_type) is not None

    def parse_bytes(self, file_bytes: bytes, file_name: str, file_type: str) -> DoclingParseResult:
        if not self.is_available:
            raise RuntimeError(f"Docling is not available: {DOCLING_IMPORT_ERROR}")

        input_format = self._detect_input_format(file_name=file_name, file_type=file_type)
        if input_format is None:
            raise ValueError(f"Docling does not support file '{file_name}' ({file_type})")

        converter = self._get_converter()
        stream = DocumentStream(
            name=self._normalize_stream_name(file_name=file_name, input_format=input_format),
            stream=BytesIO(file_bytes),
        )
        conversion = converter.convert(
            stream,
            max_file_size=max(self.MAX_FILE_SIZE_BYTES, len(file_bytes)),
            max_num_pages=self.MAX_NUM_PAGES,
        )

        status = getattr(conversion, "status", None)
        document = getattr(conversion, "document", None)
        if document is None:
            raise RuntimeError("Docling conversion completed without a document payload")

        if status not in (None, ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS):
            raise RuntimeError(f"Docling conversion failed with status={status}")

        markdown = document.export_to_markdown().strip()
        raw_text = document.export_to_markdown(strict_text=True).strip()
        chunks = self._chunk_document(document=document)

        metadata = {
            "parser": "docling",
            "inputFormat": getattr(input_format, "value", str(input_format)),
            "conversionStatus": getattr(status, "value", str(status)) if status is not None else "unknown",
            "chunkCount": len(chunks),
            "markdownChars": len(markdown),
            "textChars": len(raw_text),
        }

        return DoclingParseResult(
            raw_text=raw_text,
            markdown=markdown,
            chunks=chunks,
            metadata=metadata,
        )

    def _get_converter(self) -> "DocumentConverter":
        if self._converter is not None:
            return self._converter

        pdf_options = PdfPipelineOptions()
        pdf_options.do_ocr = True
        pdf_options.do_table_structure = True

        self._converter = DocumentConverter(
            allowed_formats=[
                InputFormat.PDF,
                InputFormat.IMAGE,
                InputFormat.DOCX,
                InputFormat.PPTX,
                InputFormat.XLSX,
                InputFormat.HTML,
                InputFormat.MD,
                InputFormat.CSV,
            ],
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options),
            },
        )
        return self._converter

    def _get_chunker(self) -> "HierarchicalChunker":
        if self._chunker is None:
            self._chunker = HierarchicalChunker()
        return self._chunker

    def _chunk_document(self, document: Any) -> List[str]:
        chunker = self._get_chunker()
        chunks: List[str] = []

        for chunk in chunker.chunk(document):
            contextualized = chunker.contextualize(chunk=chunk).strip()
            if contextualized:
                chunks.append(contextualized)

        if not chunks:
            fallback_text = document.export_to_markdown(strict_text=True).strip()
            if fallback_text:
                chunks.append(fallback_text)

        return chunks

    def _detect_input_format(self, file_name: str, file_type: str) -> Optional["InputFormat"]:
        input_format = self.MIME_TO_FORMAT.get((file_type or "").lower())
        if input_format is not None:
            return input_format

        suffix = Path(file_name or "").suffix.lower()
        return self.SUFFIX_TO_FORMAT.get(suffix)

    def _normalize_stream_name(self, file_name: str, input_format: "InputFormat") -> str:
        path = Path(file_name or "document")
        if path.suffix:
            return path.name

        format_suffixes = {
            InputFormat.PDF: ".pdf",
            InputFormat.IMAGE: ".png",
            InputFormat.DOCX: ".docx",
            InputFormat.PPTX: ".pptx",
            InputFormat.XLSX: ".xlsx",
            InputFormat.HTML: ".html",
            InputFormat.MD: ".md",
            InputFormat.CSV: ".csv",
        }
        return f"{path.name}{format_suffixes.get(input_format, '')}"


docling_service = DoclingService()
