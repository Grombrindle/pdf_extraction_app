import base64
import json
import os
import fitz  # PyMuPDF
from django.utils.html import escape
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse
from django.core.serializers.json import DjangoJSONEncoder
from .models import (
    Project,
    PDFDocument,
    PDFAnnotation,
    ExtractionData,
    ExtractionTemplate,
)
from .forms import PDFForm
from .utils import (
    get_color_for_variable,
    get_template_variables,
)  # Import the new function


@login_required
def dashboard(request):
    """Dashboard view - shows user's projects"""
    projects = Project.objects.filter(created_by=request.user)
    return render(
        request,
        "extraction/dashboard.html",
        {"projects": projects, "page_title": "Dashboard"},
    )


@login_required
def upload_pdf(request):
    """Handle PDF upload - like Laravel controller method"""
    if request.method == "POST":
        form = PDFForm(request.POST, request.FILES)
        if form.is_valid():
            pdf_doc = form.save(commit=False)
            pdf_doc.created_by = request.user
            pdf_doc.save()
            messages.success(request, "PDF uploaded successfully!")
            return redirect("dashboard")
    else:
        form = PDFForm()

    return render(
        request,
        "extraction/upload_pdf.html",
        {"form": form, "page_title": "Upload PDF"},
    )


@login_required
def pdf_viewer(request, pdf_id):
    pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)

    # Check permissions
    if request.user != pdf_doc.project.created_by and not request.user.is_superuser:
        return HttpResponse("Unauthorized", status=403)

    # Get all annotations for this PDF
    annotations = PDFAnnotation.objects.filter(pdf_document=pdf_doc).values(
        "id",
        "page_number",
        "text_selected",
        "coordinates",
        "comment",
        "annotation_color",
        "variable_name",
        "user__username",
        "created_at",
    )

    # Get template variables using the new function
    template_variables = get_template_variables(pdf_doc)

    context = {
        "pdf_doc": pdf_doc,
        "template_variables": template_variables,
        "pdf_url": pdf_doc.file.url,
        "annotations_json": json.dumps(list(annotations), cls=DjangoJSONEncoder),
        "user_color": get_user_color(request.user),
    }
    return render(request, "extraction/pdf_viewer.html", context)


@login_required
@csrf_exempt
def save_annotation(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    try:
        data = json.loads(request.body)
        pdf_id = data["pdf_id"]
        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)

        coordinates = data.get("coords", [])

        annotation = PDFAnnotation.objects.create(
            pdf_document=pdf_doc,
            user=request.user,
            page_number=data["page_number"],
            text_selected=data["text"],
            coordinates=coordinates,
            variable_name=data.get("variable_name"),
            comment=data.get("comment", ""),
            annotation_color=get_user_color(request.user),
        )

        if data.get("variable_name"):
            update_extraction_table(
                pdf_doc,
                request.user,
                data["variable_name"],
                data["text"],
                data.get("comment", ""),
            )

        return JsonResponse({"success": True, "id": annotation.id})

    except Exception as e:
        print(f"Annotation Error: {str(e)}")
        return JsonResponse({"success": False, "error": str(e)}, status=400)


@login_required
@csrf_exempt
def save_extraction_data(request):
    """Save all extraction data as JSON"""
    if request.method != "POST":
        return JsonResponse({"error": "Only POST method allowed"}, status=405)

    try:
        data = json.loads(request.body)
        pdf_id = data["pdf_id"]
        extraction_data = data["extraction_data"]

        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)

        # Save to JSON field
        pdf_doc.extraction_data = extraction_data
        pdf_doc.save()

        # Also save individual records
        for item in extraction_data:
            ExtractionData.objects.update_or_create(
                pdf_document=pdf_doc,
                user=request.user,
                variable_name=item["variable"],
                defaults={
                    "value": item["value"],
                    "comment": item.get("comment", ""),
                    "is_verified": False,
                },
            )

        return JsonResponse(
            {
                "success": True,
                "saved_count": len(extraction_data),
                "message": f"Successfully saved {len(extraction_data)} data points",
            }
        )

    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)


@login_required
@csrf_exempt
def save_pdf_notes(request):
    """Save study notes"""
    if request.method != "POST":
        return JsonResponse({"error": "Only POST method allowed"}, status=405)

    try:
        data = json.loads(request.body)
        pdf_id = data["pdf_id"]
        notes = data["notes"]

        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)
        pdf_doc.notes = notes
        pdf_doc.save()

        return JsonResponse({"success": True})

    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)}, status=400)


def get_user_color(user):
    """Assign consistent colors to users"""
    colors = ["#FFD700", "#FF6347", "#32CD32", "#1E90FF", "#9370DB", "#FF69B4"]
    return colors[user.id % len(colors)]


def update_extraction_table(pdf_doc, user, variable_name, text, comment):
    """Update the extraction table with the new data"""
    ExtractionData.objects.update_or_create(
        pdf_document=pdf_doc,
        user=user,
        variable_name=variable_name,
        defaults={"value": text, "comment": comment, "is_verified": False},
    )


def convert_pdf_to_html(pdf_path):
    """Convert PDF to clean HTML/CSS using PyMuPDF"""
    doc = fitz.open(pdf_path)
    html_pages = []

    for page_num in range(len(doc)):
        page = doc[page_num]

        # Get page dimensions for proper scaling
        page_width = page.rect.width
        page_height = page.rect.height

        # Extract text with formatting information
        blocks = page.get_text("dict")["blocks"]

        # Build page HTML
        page_html = f'<div class="pdf-page" id="page-{page_num + 1}" data-page-num="{page_num + 1}" style="width: {page_width}px; min-height: {page_height}px; position: relative;">'

        for block in blocks:
            if block["type"] == 0:  # Text block
                for line in block["lines"]:
                    line_html = '<div class="text-line" style="position: absolute; '
                    line_html += f"top: {line['bbox'][1]}px; "
                    line_html += f"left: {line['bbox'][0]}px; "
                    line_html += f"width: {line['bbox'][2] - line['bbox'][0]}px; "
                    line_html += f"height: {line['bbox'][3] - line['bbox'][1]}px; "
                    line_html += '">'

                    for span in line["spans"]:
                        span_style = f"font-family: '{span['font']}'; "
                        span_style += f"font-size: {span['size']}px; "
                        span_style += f"color: rgb({int(span['color'][0] * 255)}, {int(span['color'][1] * 255)}, {int(span['color'][2] * 255)}); "

                        if span["flags"] & 2:  # Bold
                            span_style += "font-weight: bold; "
                        if span["flags"] & 1:  # Italic
                            span_style += "font-style: italic; "

                        text_content = (
                            span["text"].replace("<", "&lt;").replace(">", "&gt;")
                        )


def convert_pdf_to_html(pdf_path):
    """Convert PDF to clean HTML/CSS using PyMuPDF with better error handling"""
    print(f"Starting conversion for: {pdf_path}")

    try:
        # Check if file exists and is readable
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        file_size = os.path.getsize(pdf_path)
        if file_size == 0:
            raise ValueError(f"PDF file is empty: {pdf_path}")

        print(f"File size: {file_size} bytes")

        # Open the document
        print("Opening PDF document...")
        doc = fitz.open(pdf_path)
        print(f"Successfully opened document with {len(doc)} pages")

        if len(doc) == 0:
            raise ValueError("PDF contains no pages")

        html_pages = []

        for page_num in range(len(doc)):
            print(f"Processing page {page_num + 1}/{len(doc)}...")
            page = doc[page_num]

            # Get page dimensions for proper scaling
            page_width = page.rect.width
            page_height = page.rect.height
            print(f"Page {page_num + 1} dimensions: {page_width}x{page_height}")

            # Extract text with formatting information
            try:
                text_dict = page.get_text("dict")
                blocks = text_dict["blocks"]
                print(f"Page {page_num + 1} has {len(blocks)} blocks")
            except Exception as e:
                print(f"Warning: Could not extract text from page {page_num + 1}: {e}")
                blocks = []

            # Build page HTML
            page_html = f'<div class="pdf-page" id="page-{page_num + 1}" data-page-num="{page_num + 1}" style="width: {page_width}px; min-height: {page_height}px; position: relative; margin: 0 auto; background: white; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">'

            for block in blocks:
                try:
                    if block["type"] == 0:  # Text block
                        for line in block["lines"]:
                            line_html = (
                                '<div class="text-line" style="position: absolute; '
                            )
                            line_html += f"top: {line['bbox'][1]}px; "
                            line_html += f"left: {line['bbox'][0]}px; "
                            line_html += (
                                f"width: {line['bbox'][2] - line['bbox'][0]}px; "
                            )
                            line_html += (
                                f"height: {line['bbox'][3] - line['bbox'][1]}px; "
                            )
                            line_html += '">'

                            for span in line["spans"]:
                                span_style = f"font-family: '{span['font']}'; "
                                span_style += f"font-size: {span['size']}px; "

                                # Handle color - PyMuPDF returns floats 0-1, convert to 0-255
                                try:
                                    r = int(span["color"][0] * 255)
                                    g = int(span["color"][1] * 255)
                                    b = int(span["color"][2] * 255)
                                    span_style += f"color: rgb({r}, {g}, {b}); "
                                except (IndexError, TypeError):
                                    span_style += (
                                        "color: rgb(0, 0, 0); "  # Default to black
                                    )

                                if span["flags"] & 2:  # Bold
                                    span_style += "font-weight: bold; "
                                if span["flags"] & 1:  # Italic
                                    span_style += "font-style: italic; "

                                # Clean the text content
                                text_content = span["text"]
                                if text_content.strip() == "":  # Skip empty spans
                                    continue

                                text_content = text_content.replace(
                                    "<", "&lt;"
                                ).replace(">", "&gt;")
                                line_html += f'<span class="text-span" style="{span_style}">{text_content}</span>'

                            line_html += "</div>"
                            page_html += line_html

                    elif block["type"] == 1:  # Image block
                        try:
                            image = block["image"]
                            if isinstance(image, bytes) and len(image) > 0:
                                img_base64 = base64.b64encode(image).decode("utf-8")
                                page_html += f'<img src="data:image/png;base64,{img_base64}" class="pdf-image" '
                                page_html += f'style="position: absolute; top: {block["bbox"][1]}px; left: {block["bbox"][0]}px; '
                                page_html += f'width: {block["bbox"][2] - block["bbox"][0]}px; height: {block["bbox"][3] - block["bbox"][1]}px; object-fit: contain;" />'
                        except Exception as e:
                            print(
                                f"Warning: Error processing image on page {page_num + 1}: {e}"
                            )

                except Exception as e:
                    print(
                        f"Warning: Error processing block on page {page_num + 1}: {e}"
                    )
                    continue

            page_html += "</div>"
            html_pages.append(page_html)
            print(f"Completed page {page_num + 1}")

        doc.close()
        print("PDF document closed successfully")

        if not html_pages:
            raise ValueError("No pages were successfully converted to HTML")

        final_html = "\n".join(html_pages)
        print(
            f"Conversion completed successfully. Output size: {len(final_html)} characters"
        )

        # Add a success indicator
        final_html = f'<div class="conversion-success" style="display: none;">PDF converted successfully</div>\n{final_html}'

        return final_html

    except Exception as e:
        print(f"🚨 Conversion failed with error: {str(e)}")
        import traceback

        traceback.print_exc()
        raise


@login_required
def pdf_html_editor_view(request, pdf_id):
    pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)

    # Check permissions (same as pdf_viewer)
    if request.user != pdf_doc.project.created_by and not request.user.is_superuser:
        return HttpResponse("Unauthorized", status=403)

    # Get template variables first (we need these even if conversion fails)
    template_variables = get_template_variables(pdf_doc)

    # Check if file exists and is readable
    pdf_path = pdf_doc.file.path
    if not os.path.exists(pdf_path):
        error_message = f"PDF file not found at path: {pdf_path}"
        print(error_message)
        context = {
            "error_message": error_message,
            "pdf_doc": pdf_doc,
            "template_variables": template_variables,
            "annotations": [],
            "annotations_json": "[]",
        }
        return render(request, "extraction/html_editor.html", context)

    try:
        # Try to open the PDF first to check if it's valid
        try:
            doc = fitz.open(pdf_path)
            doc.close()
            print(f"Successfully opened PDF: {pdf_path}")
        except Exception as e:
            error_message = f"Failed to open PDF file: {str(e)}"
            print(error_message)
            raise Exception(error_message)

        # Convert PDF to HTML if not already done or if conversion failed previously
        if (
            not hasattr(pdf_doc, "html_content")
            or not pdf_doc.html_content
            or "Error converting PDF" in pdf_doc.html_content
        ):
            print(f"Converting PDF to HTML: {pdf_path}")
            html_content = convert_pdf_to_html(pdf_path)

            if (
                not html_content or len(html_content.strip()) < 100
            ):  # Check if conversion produced meaningful content
                raise Exception("Conversion produced empty or very small HTML content")

            pdf_doc.html_content = html_content
            pdf_doc.save()
            print(f"Successfully converted and saved HTML for PDF ID: {pdf_id}")
        else:
            print(f"Using existing HTML content for PDF ID: {pdf_id}")

    except Exception as e:
        error_message = f"PDF to HTML conversion error: {str(e)}"
        print(f"🚨 CRITICAL ERROR: {error_message}")
        print(f"PDF Path: {pdf_path}")
        print(f"File exists: {os.path.exists(pdf_path)}")
        print(
            f"File size: {os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 'N/A'} bytes"
        )

        # Try to get more debug info
        try:
            import subprocess

            # Try to run a simple pdfinfo command if available
            result = subprocess.run(
                ["pdfinfo", pdf_path], capture_output=True, text=True, timeout=5
            )
            print(f"PDF Info:\n{result.stdout}")
        except Exception as info_e:
            print(f"Could not get PDF info: {info_e}")

        # Create a detailed error message for the user
        pdf_doc.html_content = f"""
        <div class="alert alert-danger m-4">
            <h4 class="alert-heading">🚨 PDF Conversion Failed</h4>
            <p><strong>Error:</strong> {error_message}</p>
            <p><strong>PDF Path:</strong> {pdf_path}</p>
            <p><strong>File Status:</strong> {"Exists" if os.path.exists(pdf_path) else "Does not exist"}</p>
            <p class="mt-3">
                <strong>Debug Steps:</strong>
                <ul>
                    <li>Check if the PDF file exists at the specified path</li>
                    <li>Verify the PDF is not corrupted (try opening it manually)</li>
                    <li>Ensure PyMuPDF is installed: <code>pip install PyMuPDF Pillow</code></li>
                    <li>Check file permissions: the web server needs read access to the PDF file</li>
                </ul>
            </p>
            <div class="mt-3">
                <a href="{reverse("pdf_viewer", args=[pdf_id])}" class="btn btn-primary">
                    <i class="fas fa-eye"></i> View Original PDF Instead
                </a>
            </div>
        </div>
        """
        pdf_doc.save()

    # Get all annotations for this PDF (same as pdf_viewer but simplified)
    annotations = PDFAnnotation.objects.filter(pdf_document=pdf_doc).values(
        "id",
        "text_selected",
        "page_number",
        "variable_name",
        "comment",
        "annotation_color",
        "created_at",
    )

    context = {
        "html_content": pdf_doc.html_content,
        "pdf_doc": pdf_doc,
        "template_variables": template_variables,
        "annotations": list(annotations),
        "annotations_json": json.dumps(list(annotations), cls=DjangoJSONEncoder),
    }

    return render(request, "extraction/html_editor.html", context)


@login_required
@csrf_exempt
def save_html_annotation(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)

            pdf_doc = get_object_or_404(PDFDocument, id=data["pdf_id"])

            # Get color based on variable name or use default
            annotation_color = (
                get_color_for_variable(data["variable_name"])
                if data.get("variable_name")
                else get_user_color(request.user)
            )

            # Create annotation
            annotation = PDFAnnotation.objects.create(
                pdf_document=pdf_doc,
                user=request.user,
                text_selected=data["text"],
                page_number=data["page_number"],
                variable_name=data.get("variable_name"),
                comment=data.get("comment", ""),
                annotation_color=annotation_color,
                html_element_id=data.get(
                    "html_element_id"
                ),  # Store the HTML element ID
            )

            # Also update extraction data if it's a variable
            if data.get("variable_name"):
                update_extraction_table(
                    pdf_doc,
                    request.user,
                    data["variable_name"],
                    data["text"],
                    data.get("comment", ""),
                )

            return JsonResponse({"success": True, "annotation_id": annotation.id})
        except Exception as e:
            print(f"HTML Annotation Error: {str(e)}")
            return JsonResponse({"success": False, "error": str(e)}, status=400)
