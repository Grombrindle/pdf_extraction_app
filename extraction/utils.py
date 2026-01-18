# extraction/utils.py
def get_color_for_variable(variable_name):
    colors = {
        "patient_name": "#FF6B6B",
        "date_of_birth": "#4ECDC4",
        "diagnosis": "#45B7D1",
        "medication": "#96CEB4",
        "dosage": "#FECA57",
        "physician": "#FF9FF3",
    }
    return colors.get(variable_name, "#FFD166")  # Yellow as default


def get_template_variables(pdf_doc):
    """Get template variables for a PDF document"""
    template_variables = []
    template = pdf_doc.project.templates.first()
    if template and template.variables:
        template_variables = list(template.variables.keys())
    return template_variables
