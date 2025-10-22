from fastapi import FastAPI, UploadFile, File, HTTPException
import textract
import os
import uuid
import tempfile
import asyncio
from typing import Dict, Any

app = FastAPI(title="Text Extract API", version="1.3")

# Supported file extensions
TEXT_BASED_EXTENSIONS = {'.yaml', '.yml', '.md', '.txt', '.json', '.xml', '.csv'}
TEXTRACT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.rtf'}


def extract_text_content(file_path: str) -> Dict[str, Any]:
    """
    Extract text file content directly
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return {"raw_text": content}
    except UnicodeDecodeError:
        # Try with different encoding if UTF-8 fails
        with open(file_path, 'r', encoding='latin-1') as f:
            content = f.read()
        return {"raw_text": content}


@app.post("/extract")
async def extract_text(file: UploadFile = File(...)):
    """
    Extract text from various file formats including YAML, MD, and other documents
    """
    tmp_dir = tempfile.gettempdir()
    unique_name = f"{uuid.uuid4()}_{file.filename}"
    temp_path = os.path.join(tmp_dir, unique_name)

    file_extension = os.path.splitext(file.filename)[1].lower()

    try:
        # Read and write file contents
        contents = await file.read()

        # Check if file is empty
        if len(contents) == 0:
            raise HTTPException(status_code=400, detail="File is empty")

        with open(temp_path, "wb") as f:
            f.write(contents)

        # Handle text-based files directly
        if file_extension in TEXT_BASED_EXTENSIONS:
            loop = asyncio.get_event_loop()
            text_data = await loop.run_in_executor(
                None,
                extract_text_content,
                temp_path
            )

            return {
                "filename": file.filename,
                "content": text_data["raw_text"],
                "method": "direct_read"
            }

        # Handle binary/structured documents with textract
        elif file_extension in TEXTRACT_EXTENSIONS:
            loop = asyncio.get_event_loop()

            try:
                text_bytes = await loop.run_in_executor(
                    None,
                    lambda: textract.process(
                        temp_path,
                        extension=file_extension,  # Explicitly specify extension
                        encoding="utf-8"
                    )
                )

                text = text_bytes.decode("utf-8", errors="ignore").strip()

                return {
                    "filename": file.filename,
                    "content": text,
                    "method": "textract"
                }

            except Exception as textract_error:
                error_msg = str(textract_error).lower()

                # Fallback: try reading as text if it's a zip-related error
                if "zip" in error_msg or "not a valid" in error_msg:
                    try:
                        text_data = extract_text_content(temp_path)
                        return {
                            "filename": file.filename,
                            "content": text_data["raw_text"],
                            "method": "fallback_text",
                            "warning": f"Document processing failed, used text fallback: {str(textract_error)}"
                        }
                    except Exception as fallback_error:
                        raise HTTPException(
                            status_code=400,
                            detail=f"File appears corrupted. Original error: {str(textract_error)}"
                        )

                # Re-raise if it's not a corruption issue
                raise HTTPException(
                    status_code=500,
                    detail=f"Text extraction failed: {str(textract_error)}"
                )

        else:
            # Unsupported file type - try textract anyway as last resort
            try:
                loop = asyncio.get_event_loop()
                text_bytes = await loop.run_in_executor(
                    None,
                    lambda: textract.process(temp_path, encoding="utf-8")
                )
                text = text_bytes.decode("utf-8", errors="ignore").strip()

                return {
                    "filename": file.filename,
                    "content": text,
                    "method": "textract_experimental",
                    "warning": "File type not explicitly supported"
                }
            except Exception as e:
                raise HTTPException(
                    status_code=415,
                    detail=f"Unsupported file type: {file_extension}. Error: {str(e)}"
                )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Extraction failed: {str(e)}"
        )

    finally:
        # Cleanup
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


@app.get("/supported-formats")
async def supported_formats():
    """
    List supported file formats
    """
    return {
        "text_based": list(TEXT_BASED_EXTENSIONS),
        "document_based": list(TEXTRACT_EXTENSIONS),
        "note": "Other formats may work but are not guaranteed"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "version": "1.3"}