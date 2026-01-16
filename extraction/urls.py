from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from extraction import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("upload-pdf/", views.upload_pdf, name="upload_pdf"),
    path("pdf/<int:pdf_id>/viewer/", views.pdf_viewer, name="pdf_viewer"),
    path("api/save-annotation/", views.save_annotation, name="save_annotation"),
    path(
        "api/save-extraction-data/",
        views.save_extraction_data,
        name="save_extraction_data",
    ),
    path("api/save-pdf-notes/", views.save_pdf_notes, name="save_pdf_notes"),
]

# ============ CRITICAL FOR STATIC FILES IN DEVELOPMENT ============
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
# ==================================================================
