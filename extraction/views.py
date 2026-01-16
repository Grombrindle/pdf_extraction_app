
import json
import pymupdf  # fitz
from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import  HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse
from .models import Project, PDFDocument, PDFAnnotation,  ExtractionData
from .forms import PDFForm

@login_required
def dashboard(request):
    """Dashboard view - shows user's projects"""
    projects = Project.objects.filter(created_by=request.user)
    return render(request, 'extraction/dashboard.html', {
        'projects': projects,
        'page_title': 'Dashboard'
    })

@login_required
def upload_pdf(request):
    """Handle PDF upload - like Laravel controller method"""
    if request.method == 'POST':
        form = PDFForm(request.POST, request.FILES)
        if form.is_valid():
            pdf_doc = form.save(commit=False)
            pdf_doc.created_by = request.user
            pdf_doc.save()
            messages.success(request, 'PDF uploaded successfully!')
            return redirect('dashboard')
    else:
        form = PDFForm()
    
    return render(request, 'extraction/upload_pdf.html', {
        'form': form,
        'page_title': 'Upload PDF'
    })

# views.py

# extraction/views.py

@login_required
def pdf_viewer(request, pdf_id):
    pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)
    
    # Check permissions
    if request.user != pdf_doc.project.created_by and not request.user.is_superuser:
        return HttpResponse("Unauthorized", status=403)

    # Get all annotations for this PDF
    # IMPORTANT: We use .values() to make it JSON-serializable
    annotations = PDFAnnotation.objects.filter(pdf_document=pdf_doc).values(
        'id', 'page_number', 'text_selected', 'coordinates', 
        'comment', 'annotation_color', 'variable_name', 'user__username'
    )

    template_variables = []
    template = pdf_doc.project.templates.first()
    if template and template.variables:
        template_variables = list(template.variables.keys())

    context = {
        'pdf_doc': pdf_doc,
        'template_variables': template_variables,
        'pdf_url': pdf_doc.file.url,
        'annotations_json': json.dumps(list(annotations), cls=DjangoJSONEncoder),
        'user_color': get_user_color(request.user),
    }
    return render(request, 'extraction/pdf_viewer.html', context)
# views.py (Update the save_annotation function)
# In extraction/views.py

@login_required
@csrf_exempt
def save_annotation(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    
    try:
        data = json.loads(request.body)
        pdf_id = data['pdf_id']
        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)
        
        # FIX: Change 'rect' to 'coords' to match the JS
        coordinates = data.get('coords', []) 

        annotation = PDFAnnotation.objects.create(
            pdf_document=pdf_doc,
            user=request.user,
            page_number=data['page_number'],
            text_selected=data['text'],
            coordinates=coordinates,  # Use the corrected variable
            variable_name=data.get('variable_name'),
            comment=data.get('comment', ''),
            annotation_color=get_user_color(request.user)
        )
        
        if data.get('variable_name'):
            update_extraction_table(
                pdf_doc, 
                request.user, 
                data['variable_name'], 
                data['text'], 
                data.get('comment', '')
            )
        
        return JsonResponse({'success': True, 'id': annotation.id})
        
    except Exception as e:
        # This will now print the actual error to your terminal for easier debugging
        print(f"Annotation Error: {str(e)}") 
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
@login_required
@csrf_exempt
def save_extraction_data(request):
    """Save all extraction data as JSON"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        pdf_id = data['pdf_id']
        extraction_data = data['extraction_data']
        
        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)
        
        # Save to JSON field
        pdf_doc.extraction_data = extraction_data
        pdf_doc.save()
        
        # Also save individual records
        for item in extraction_data:
            ExtractionData.objects.update_or_create(
                pdf_document=pdf_doc,
                user=request.user,
                variable_name=item['variable'],
                defaults={
                    'value': item['value'],
                    'comment': item.get('comment', ''),
                    'is_verified': False
                }
            )
        
        return JsonResponse({
            'success': True,
            'saved_count': len(extraction_data),
            'message': f'Successfully saved {len(extraction_data)} data points'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)
    
@login_required
@csrf_exempt
def save_pdf_notes(request):
    """Save study notes"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        pdf_id = data['pdf_id']
        notes = data['notes']
        
        pdf_doc = get_object_or_404(PDFDocument, id=pdf_id)
        pdf_doc.notes = notes
        pdf_doc.save()
        
        return JsonResponse({'success': True})
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)

def get_user_color(user):
    """Assign consistent colors to users"""
    colors = ['#FFD700', '#FF6347', '#32CD32', '#1E90FF', '#9370DB', '#FF69B4']
    return colors[user.id % len(colors)]

def update_extraction_table(pdf_doc, user, variable_name, text, comment):
    """Update the extraction table with the new data"""
    # Create or update extraction data entry
    ExtractionData.objects.update_or_create(
        pdf_document=pdf_doc,
        user=user,
        variable_name=variable_name,
        defaults={
            'value': text,
            'comment': comment,
            'is_verified': False
        }
    )



def save_highlight(request):
    if request.method == 'POST':
        pdf_path = "path/to/your/file.pdf"
        doc = pymupdf.open(pdf_path)
        
        page_num = int(request.POST.get('page'))
        text_to_highlight = request.POST.get('text')
        comment = request.POST.get('comment')

        page = doc[page_num - 1] # PyMuPDF is 0-indexed
        
        # 1. SEARCH: PyMuPDF finds the exact rectangles for that text
        text_instances = page.search_for(text_to_highlight)

        # 2. HIGHLIGHT: Apply the highlight
        for inst in text_instances:
            annot = page.add_highlight_annot(inst)
            annot.set_info(content=comment) # This saves your comment!
            annot.update()

        # 3. SAVE: Overwrite or save as a version
        doc.save(pdf_path, incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
        doc.close()

        return JsonResponse({'status': 'success'})
    
def get_pdf_with_comments(pdf_path):
    doc = pymupdf.open(pdf_path)
    annotations = []
    for page in doc:
        for annot in page.annots():
            if annot.type[0] == 8:  # 8 is the code for Highlight
                annotations.append({
                    'text': page.get_text("text", clip=annot.rect),
                    'comment': annot.info.get('content'),
                    'page': page.number + 1
                })
    return annotations