from django import forms

from .models import Ticket

# Altura minima 42px: cumple el minimo de area tactil en pantallas chicas.
BASE = (
    "w-full min-h-[42px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 "
    "transition-colors duration-150 placeholder:text-slate-400 "
    "focus:border-brand-700 disabled:bg-slate-50 disabled:text-slate-500 "
    "dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-500 "
    "dark:focus:border-brand-500 dark:disabled:bg-slate-900 dark:disabled:text-slate-500"
)


class TicketForm(forms.ModelForm):
    """Formulario de alta y edicion. Los 8 campos que pidio el negocio."""

    class Meta:
        model = Ticket
        fields = [
            "nombre",
            "categoria",
            "fecha_solicitada",
            "funcional_solicitante",
            "descripcion",
            "avance",
            "asignado",
            "observacion",
            "estatus",
        ]
        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": BASE, "placeholder": "Título del proyecto o incidencia"}
            ),
            "categoria": forms.Select(attrs={"class": BASE}),
            "fecha_solicitada": forms.DateInput(
                attrs={"class": BASE, "type": "date"}, format="%Y-%m-%d"
            ),
            "funcional_solicitante": forms.TextInput(
                attrs={"class": BASE, "placeholder": "Área o persona que solicita"}
            ),
            "descripcion": forms.Textarea(
                attrs={"class": BASE, "rows": 4, "placeholder": "Detalle técnico o funcional"}
            ),
            "avance": forms.NumberInput(
                attrs={"class": BASE + " tabular", "min": 0, "max": 100, "step": 5}
            ),
            "asignado": forms.TextInput(
                attrs={"class": BASE, "placeholder": "Quién lo atiende"}
            ),
            "observacion": forms.Textarea(
                attrs={"class": BASE, "rows": 3, "placeholder": "Comentarios o bloqueos"}
            ),
            "estatus": forms.Select(choices=Ticket.ESTATUS, attrs={"class": BASE}),
        }

    def clean_avance(self):
        avance = self.cleaned_data["avance"]
        if not 0 <= avance <= 100:
            raise forms.ValidationError("El avance debe estar entre 0 y 100.")
        return avance


class ImportForm(forms.Form):
    archivo = forms.FileField(
        label="Archivo de pendientes",
        help_text="Formato .xlsx o .docx con los bloques de Proyectos, Requerimientos e Incidencias.",
        widget=forms.ClearableFileInput(
            attrs={
                "class": (
                    "block w-full cursor-pointer rounded-lg border border-dashed border-slate-300 "
                    "bg-slate-50 p-3 text-sm text-slate-600 transition-colors duration-150 "
                    "hover:border-brand-600 hover:bg-brand-50 "
                    "file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-brand-800 "
                    "file:px-4 file:py-2 file:text-sm file:font-semibold file:text-white "
                    "hover:file:bg-brand-900 "
                    "dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 "
                    "dark:hover:border-brand-500 dark:hover:bg-slate-800 "
                    "dark:file:bg-brand-600 dark:hover:file:bg-brand-500"
                ),
                "accept": ".xlsx,.xls,.docx",
            }
        ),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if not archivo.name.lower().endswith((".xlsx", ".xls", ".docx")):
            raise forms.ValidationError("Solo se aceptan archivos .xlsx, .xls o .docx.")
        if archivo.size > 25 * 1024 * 1024:
            raise forms.ValidationError("El archivo supera los 25 MB.")
        return archivo
