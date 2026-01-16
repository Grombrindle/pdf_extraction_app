from django import forms
from .models import PDFDocument

class PDFForm(forms.ModelForm):
    """Like Laravel Form Request validation + Blade form generation"""
    class Meta:
        model = PDFDocument
        fields = ['file', 'project']
        widgets = {
            'file': forms.FileInput(attrs={'accept': 'application/pdf'}),  # Like Laravel's <input type="file">
        }
    
    def clean_file(self):
        """Like Laravel's custom validation rules"""
        file = self.cleaned_data.get('file')
        if file and not file.name.endswith('.pdf'):
            raise forms.ValidationError('Only PDF files are allowed!')
        return file