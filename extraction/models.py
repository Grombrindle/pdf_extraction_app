from django.db import models
from django.contrib.auth.models import User


# This is like Laravel's Eloquent models
class Project(models.Model):
    """Like a Laravel Model for projects"""

    name = models.CharField(max_length=255)  # Like $table->string('name')
    description = models.TextField(
        blank=True
    )  # Like $table->text('description')->nullable()
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE
    )  # Like foreignId('user_id')
    created_at = models.DateTimeField(auto_now_add=True)  # Like $table->timestamps()

    def __str__(self):
        return self.name  # Like __toString() in PHP


class PDFDocument(models.Model):
    """Model for uploaded PDF files"""

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="documents"
    )
    file = models.FileField(upload_to="pdfs/")  # Like Laravel's Storage::put()
    original_filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    extraction_data = models.JSONField(null=True, blank=True, default=dict)
    notes = models.TextField(null=True, blank=True)
    html_content = models.TextField(
        blank=True, null=True, help_text="HTML version of the PDF for editing"
    )

    def __str__(self):
        return self.original_filename


class ExtractionTemplate(models.Model):
    """Template for data extraction (like your SR extraction template)"""

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE, related_name="templates"
    )
    name = models.CharField(max_length=255)
    variables = (
        models.JSONField()
    )  # Stores template variables as JSON (like Laravel's casts to array)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class PDFAnnotation(models.Model):
    """Store all annotations/highlights - like Laravel's pivot tables but more complex"""

    pdf_document = models.ForeignKey(
        PDFDocument, on_delete=models.CASCADE, related_name="annotations"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE
    )  # Which user made this annotation
    page_number = models.IntegerField()  # Which page
    text_selected = models.TextField()  # The actual text selected
    coordinates = models.JSONField()  # x1, y1, x2, y2 coordinates for highlighting
    variable_name = models.CharField(
        max_length=255, null=True, blank=True
    )  # Which template variable
    comment = models.TextField(null=True, blank=True)  # Comments that don't go in table
    created_at = models.DateTimeField(auto_now_add=True)
    annotation_color = models.CharField(
        max_length=7, default="#FFD700"
    )  # Color code per user

    def __str__(self):
        return f"{self.user.username} - {self.text_selected[:50]}..."


class ExtractionData(models.Model):
    """Stores extracted data for each variable"""

    pdf_document = models.ForeignKey(
        PDFDocument, on_delete=models.CASCADE, related_name="extraction_data_entries"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    variable_name = models.CharField(max_length=255)
    value = models.TextField()
    comment = models.TextField(blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["pdf_document", "user", "variable_name"]

    def __str__(self):
        return f"{self.pdf_document} - {self.variable_name} - {self.user.username}"
