from fastapi import FastAPI, UploadFile, File, HTTPException
import textract
import os
import uuid
import tempfile
import asyncio
from typing import Dict, Any, Optional

app = FastAPI(title="Text Extract API", version="1.2")


def extract_text_content(file_path: str) -> Dict[str, Any]:
    """
    Extract YAML file content with optional parsing
    Returns raw text and parsed data (if valid YAML)
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    return {
        "raw_text": content,
    }


@app.post("/extract")
async def extract_text(file: UploadFile = File(...)):
    """
    Extract text from various file formats including YAML
    """
    # Use a unique temp file to avoid collisions
    tmp_dir = tempfile.gettempdir()
    unique_name = f"{uuid.uuid4()}_{file.filename}"
    temp_path = os.path.join(tmp_dir, unique_name)

    # Get file extension
    file_extension = os.path.splitext(file.filename)[1].lower()

    try:
        # Read file contents asynchronously
        contents = await file.read()

        # Write file to temporary location
        with open(temp_path, "wb") as f:
            f.write(contents)

        # Check if it's a YAML file
        if file_extension in ['.yaml', '.yml']:
            loop = asyncio.get_event_loop()
            yaml_data = await loop.run_in_executor(
                None,
                extract_text_content,
                temp_path
            )

            response = {
                "filename": file.filename,
                "content": yaml_data["raw_text"]
            }

            return response

        # For other file types, use textract
        else:
            loop = asyncio.get_event_loop()
            text_bytes = await loop.run_in_executor(
                None,
                lambda: textract.process(
                    temp_path,
                    input_encoding="utf-8",
                    output_encoding="utf-8"
                )
            )

            # Decode text safely
            text = text_bytes.decode("utf-8", errors="ignore").strip()

            return {
                "filename": file.filename,
                "content": text
            }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Extraction failed: {e}"
        )

    finally:
        # Always clean up temporary file
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass