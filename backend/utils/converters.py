import os
import imgkit
import base64
import tempfile

from PIL import Image
from io import BytesIO
from pathlib import Path
from playwright.async_api import async_playwright
from fastapi.responses import FileResponse


def html_to_base64_preview(html: str, width: int = 300) -> str | None:
    """Преобразует HTML в PNG и масштабирует его до нужной ширины, затем кодирует в base64."""
    options = {
        'format': 'png',
        'encoding': 'UTF-8',
        'disable-smart-width': '',
    }

    try:
        image_bytes = imgkit.from_string(html, False, options=options)

        image = Image.open(BytesIO(image_bytes))

        ratio = width / image.width
        new_height = int(image.height * ratio)
        image = image.resize((width, new_height), Image.LANCZOS)

        output = BytesIO()
        image.save(output, format='PNG')
        output.seek(0)

        # Преобразуем в base64
        encoded = base64.b64encode(output.read()).decode('utf-8')
        return f"data:image/png;base64,{encoded}"
    except Exception as e:
        print(f"[html_to_base64_preview] Ошибка: {e}")
        return None


def create_temp_file_and_response(rendered_html: str, suffix: str, media_type: str, filename: str, convert_func):
    """
    Create a temporary file and return a FileResponse.

    Args:
        rendered_html: HTML content to convert
        suffix: File extension (e.g., '.docx')
        media_type: MIME type for the response
        filename: Name of the file to return
        convert_func: Function to convert HTML to target format

    Returns:
        FileResponse: Response with the converted file
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = tmp.name
        convert_func(rendered_html, tmp_path)
    return FileResponse(tmp_path, media_type=media_type, filename=filename)


async def render_pdf_playwright(html_content: str, output_pdf_path: str) -> str:
    """
    Generate PDF from HTML string using Playwright (Async version).

    Args:
        html_content: HTML string to convert
        output_pdf_path: Path where PDF will be saved

    Returns:
        Path to generated PDF file
    """
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.html', encoding='utf-8') as tmp_html:
        tmp_html.write(html_content)
        tmp_html_path = tmp_html.name

    try:
        html_uri = Path(tmp_html_path).resolve().as_uri()

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            await page.goto(html_uri, wait_until="networkidle", timeout=30000)

            await page.evaluate("""
                () => {
                    const style = document.createElement("style");
                    style.innerHTML = `
                        @page { 
                            margin: 0; 
                            size: A4 portrait; 
                        }
                        body {
                            margin: 0 !important;
                            padding: 0 !important;
                            -webkit-print-color-adjust: exact !important;
                            print-color-adjust: exact !important;
                        }
                        * {
                            -webkit-print-color-adjust: exact !important;
                            print-color-adjust: exact !important;
                        }
                    `;
                    document.head.appendChild(style);
                }
            """)

            await page.pdf(
                path=output_pdf_path,
                format="A4",
                print_background=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )

            await browser.close()

        return output_pdf_path

    except Exception as e:
        raise Exception(f"Playwright PDF generation failed: {str(e)}")

    finally:
        try:
            os.unlink(tmp_html_path)
        except Exception as e:
            raise Exception(f"Failed to delete temporary HTML file: {str(e)}")
