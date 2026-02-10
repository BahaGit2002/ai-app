import asyncio
import concurrent.futures
import json
from pathlib import Path
from typing import Optional, Any, Coroutine

import logging

from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form

from admin.services.ai_bundle import AIBundleFactory
from core.enums import Roles
from db.database import get_db
from core.dependencies import check_access_dependency
from schemas import ResumeAIResponse, ResumeAIRequest, ParseResponse, ErrorResponse
from services.chat_service import ai_chat_service
from core.auth import get_current_user
from utils.AI import validate_ai_response
from utils.pdf_file import save_upload_file_to_temp, extract_text_from_pdf

logger = logging.getLogger(__name__)
thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=10)
router = APIRouter(prefix="/api/utils", tags=["utils"], dependencies=[Depends(check_access_dependency)])
router.ALLOWED_ROLE = Roles.USER


@router.post(
    "/resume/parse",
    status_code=status.HTTP_200_OK,
    response_model=ParseResponse,
    summary="Parse resume",
    response_description="Parsed resume data or error"
)
async def parse_resume(
    file: Optional[UploadFile] = File(None, description="PDF resume file"),
    text: Optional[str] = Form(None, description="Raw resume text"),
    db: Session = Depends(get_db),
) -> ParseResponse:
    """
    Parse resume from either:
    - PDF file (multipart/form-data)
    - Raw text (form field)

    Returns structured resume data extracted by AI.
    """
    logger.info("Parsing resume...")

    if not file and not text:
        logger.warning("Either PDF file or text input is required")
        return ParseResponse(
            error=ErrorResponse(
                code=400,
                message="Either PDF file or text input is required"
            )
        )

    if file and text:
        logger.warning("Provide either PDF file or text, not both")
        return ParseResponse(
            error=ErrorResponse(
                code=400,
                message="Provide either PDF file or text, not both"
            )
        )

    if file:
        if not file.content_type == "application/pdf":
            logger.warning(f"Invalid Content-Type: {file.content_type}")
            return ParseResponse(
                error=ErrorResponse(
                    code=400,
                    message="Only PDF files are allowed"
                )
            )
        if file.filename and not file.filename.lower().endswith(".pdf"):
            logger.warning(f"File must have .pdf: {file.filename}")
            return ParseResponse(
                error=ErrorResponse(
                    code=400,
                    message="File must have .pdf extension"
                )
            )

    temp_file_path: Optional[Path] = None

    try:
        if file:
            logger.info(f"Checking PDF file: {file.filename}")
            temp_file_path = await save_upload_file_to_temp(file)

            try:
                extracted_text = await asyncio.to_thread(extract_text_from_pdf, str(temp_file_path))
            except ValueError as e:
                logger.error(f"Error extracting text from PDF: {str(e)}")
                return ParseResponse(
                    error=ErrorResponse(
                        code=400,
                        message=str(e)
                    )
                )
            if not extracted_text or extracted_text.isspace():
                logger.warning("Could not extract text from PDF or PDF is empty")
                return ParseResponse(
                    error=ErrorResponse(
                        code=400,
                        message="Could not extract text from PDF or PDF is empty"
                    )
                )
        else:
            logger.info("Checking text input")
            extracted_text = text or ""

            if not extracted_text or extracted_text.isspace():
                logger.warning("Text input cannot be empty or whitespace only")
                return ParseResponse(
                    error=ErrorResponse(
                        code=400,
                        message="Text input cannot be empty or whitespace only"
                    )
                )

        logger.info(f"Starting AI processing. Extracted text length: {len(extracted_text)}")

        bundle = await asyncio.to_thread(AIBundleFactory.from_module, db, 'resume_parse')
        result = await ai_chat_service(bundle, extracted_text)

        if not result.choices:
            logger.error("AI service returned no choices")
            return ParseResponse(
                error=ErrorResponse(
                    code=500,
                    message="AI service returned no choices"
                )
            )

        content = result.choices[0].message.content
        logger.debug(f"Get response from AI. Content length: {len(content)} characters")

        try:
            parsed_data = json.loads(content)
            logger.info("Successfully parsed JSON response from AI")
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON response from AI: {str(e)}. Content: {content[:500]}...")
            return ParseResponse(
                error=ErrorResponse(
                    code=500,
                    message=f"Invalid AI response format: {str(e)}"
                )
            )

        logger.info("Parsed resume successfully")
        return ParseResponse(
            data=parsed_data,
            message="Resume parsed successfully",
            status=200
        )

    except Exception as e:
        logger.error(f"Error parsing resume: {str(e)}", exc_info=True)
        return ParseResponse(
            error=ErrorResponse(
                code=500,
                message=f"Failed to parse: {str(e)}"
            )
        )
    finally:
        if temp_file_path and temp_file_path.exists():
            try:
                temp_file_path.unlink()
                logger.debug(f"Deleted temporary file: {temp_file_path}")
            except OSError as e:
                logger.warning(f"Failed to delete temporary file {temp_file_path}: {str(e)}")


@router.post(
    "/resume/process",
    summary="Process resume",
    status_code=status.HTTP_200_OK,
    response_model=ResumeAIResponse,
    response_description="Processed resume data or error"
)
async def process_resume(
    data: ResumeAIRequest,
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResumeAIResponse:
    """
    Process a resume based on the provided data.

    Supports two modes:
    - "magic": Advanced processing with AI enhancements
    - "correct": Basic correction and formatting

    Args:
        data: Resume data to process including mode and resume_data
        current_user: Authenticated user from dependency
        db: Database session from dependency
    """
    logger.info(f"Resume processing request from user {current_user.id if current_user else 'anonymous'}")
    if data.mode not in ["magic", "correct"]:
        logger.warning(f"Invalid processing mode: {data.mode}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mode must be either 'magic' or 'correct'"
        )

    try:
        logger.info(f"Starting resume processing in '{data.mode}' mode")
        if data.mode == "magic":
            logger.debug("Using 'magic' bundle for AI processing")
            bundle = await asyncio.to_thread(AIBundleFactory.from_module, db, 'resume_magic')
        else:  # "correct"
            logger.debug("Using 'correct' bundle for AI processing")
            bundle = await asyncio.to_thread(AIBundleFactory.from_module, db, 'resume_correct')

        if isinstance(data.resume_data, dict):
            data_str = json.dumps(data.resume_data)
            logger.debug(f"Converted resume dict to JSON string, length: {len(data_str)}")
        else:
            data_str = str(data.resume_data)
            logger.debug(f"Using resume data as string, length: {len(data_str)}")

        logger.info("Sending data to AI for processing")
        result = await ai_chat_service(bundle, data_str)

        if not result.choices or not result.choices[0].message.content:
            logger.error("AI returned empty response")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI service returned empty response"
            )

        corrected_json_str = result.choices[0].message.content
        logger.debug(f"Received AI response, length: {len(corrected_json_str)}")

        corrected_data = validate_ai_response(corrected_json_str)

        logger.info(f"Resume processing completed successfully in '{data.mode}' mode")
        logger.debug(
            f"Processed data keys: {list(corrected_data.keys()) if isinstance(corrected_data, dict) else 'not a dict'}")

        return ResumeAIResponse(
            data=corrected_data,
            message=f"Resume processed in {data.mode} mode",
            status=200
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in resume processing: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process resume: {str(e)}"
        )
