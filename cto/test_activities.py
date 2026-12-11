from django.test import SimpleTestCase
from django import forms
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH

from .activities import normalize_activities, add_clause_activities
from .forms import PartesForm, PartesForm2


class ActivityCaptureTests(SimpleTestCase):
    def test_pasted_word_formatting_preserves_activity_lines(self):
        source = '<p style="text-align:justify"><b>ACTIVIDADES&nbsp; DIRECTAS</b></p><p>- SUPERVISIÓN\t   Y GESTIÓN<br>- DISEÑO   GRÁFICO</p><p>&nbsp;</p>'
        self.assertEqual(normalize_activities(source), 'ACTIVIDADES DIRECTAS\n- SUPERVISIÓN Y GESTIÓN\n- DISEÑO GRÁFICO')

    def test_both_capture_forms_clean_without_database_access(self):
        for cls in (PartesForm, PartesForm2):
            form = cls(initial={'actividadesParte': '<p>Una   actividad</p>'})
            self.assertIsInstance(form.fields['actividadesParte'].widget, forms.Textarea)
            self.assertEqual(form.initial['actividadesParte'], 'Una actividad')
            form.cleaned_data = {'actividadesParte': 'Uno\t dos\n\nTres'}
            self.assertEqual(form.clean_actividadesParte(), 'Uno dos\nTres')

    def test_word_activities_are_separate_left_aligned_paragraphs(self):
        document = Document()
        document.styles.add_style('CommentsStyle', WD_STYLE_TYPE.CHARACTER)
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        document.add_paragraph('Siguiente cláusula')
        add_clause_activities(paragraph, 'Las siguientes actividades: @actividadesContrato Fin.', '<p>Uno   dos<br>Tres</p>')
        self.assertEqual([p.text for p in document.paragraphs], ['Las siguientes actividades:', 'Uno dos', 'Tres', 'Fin.', 'Siguiente cláusula'])
        for p in document.paragraphs[1:4]:
            self.assertEqual(p.alignment, WD_ALIGN_PARAGRAPH.LEFT)
            self.assertNotIn('<w:br', p._p.xml)

    def test_empty_and_plain_text(self):
        self.assertEqual(normalize_activities(None), '')
        self.assertEqual(normalize_activities('Análisis y comunicación\nApoyo'), 'Análisis y comunicación\nApoyo')
