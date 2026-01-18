from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Project, PDFDocument, ExtractionTemplate


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "created_by", "created_at")
    search_fields = ("name", "description")
    list_filter = ("created_at",)


@admin.register(ExtractionTemplate)
class ExtractionTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "project")
    list_filter = ("project",)


@admin.register(PDFDocument)
class PDFDocumentAdmin(admin.ModelAdmin):
    # Add the new button to the display list
    list_display = (
        "original_filename",
        "project",
        "uploaded_at",
        "view_pdf_button",
        "html_editor_button",
    )
    list_filter = ("project",)
    search_fields = ("original_filename",)

    def view_pdf_button(self, obj):
        """Add a button to view the PDF in the custom viewer"""
        url = reverse("pdf_viewer", args=[obj.id])
        return format_html(
            '<a href="{}" class="btn btn-primary btn-sm me-1" target="_blank">'
            '<i class="fas fa-eye"></i> View PDF'
            "</a>",
            url,
        )

    view_pdf_button.short_description = "PDF Viewer"
    view_pdf_button.allow_tags = True

    def html_editor_button(self, obj):
        """Add a button to edit the PDF as HTML/CSS"""
        url = reverse("pdf_html_editor", args=[obj.id])
        return format_html(
            '<a href="{}" class="btn btn-success btn-sm" target="_blank">'
            '<i class="fas fa-edit"></i> HTML Editor'
            "</a>",
            url,
        )

    html_editor_button.short_description = "HTML Editor"
    html_editor_button.allow_tags = True
