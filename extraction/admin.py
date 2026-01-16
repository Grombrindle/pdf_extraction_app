from django.contrib import admin
from .models import Project, PDFDocument, ExtractionTemplate
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Project, PDFDocument, ExtractionTemplate

# This is Django's built-in admin dashboard (like Laravel Nova/Backpack but included by default)
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_by', 'created_at')  # Like Laravel Nova's fields()
    search_fields = ('name', 'description')  # Like Laravel Nova's searchable()
    list_filter = ('created_at',)  # Like Laravel Nova's filter()

# @admin.register(PDFDocument)
# class PDFDocumentAdmin(admin.ModelAdmin):
#     list_display = ('original_filename', 'project', 'uploaded_at')
#     list_filter = ('project',)
#     search_fields = ('original_filename',)

@admin.register(ExtractionTemplate)
class ExtractionTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'project')
    list_filter = ('project',)



@admin.register(PDFDocument)
class PDFDocumentAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'project', 'uploaded_at', 'view_pdf_button')
    list_filter = ('project',)
    search_fields = ('original_filename',)
    
    def view_pdf_button(self, obj):
        """Add a button to view the PDF in the custom viewer"""
        url = reverse('pdf_viewer', args=[obj.id])
        return format_html(
            '<a href="{}" class="btn btn-primary btn-sm" target="_blank">'
            '<i class="fas fa-eye"></i> View in PDF Viewer'
            '</a>',
            url
        )
    view_pdf_button.short_description = 'PDF Viewer'
    view_pdf_button.allow_tags = True