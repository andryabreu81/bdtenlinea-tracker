from django import template

register = template.Library()

# Color de la barra segun el estatus, para que el grafico se lea de un vistazo.
COLORES = {
    "desarrollo": "bg-amber-500",
    "calidad": "bg-brand-600",
    "produccion": "bg-emerald-600",
    "produccion controlado": "bg-emerald-700",
}

BADGES = {
    "desarrollo": "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
    "calidad": "bg-brand-100 text-brand-800 dark:bg-brand-900/50 dark:text-brand-200",
    "produccion": "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
    "produccion controlado": "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200",
}


def _clave(valor):
    texto = str(valor or "").strip().lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        texto = texto.replace(a, b)
    return texto


@register.filter
def color_estatus(valor):
    return COLORES.get(_clave(valor), "bg-slate-400")


@register.filter
def badge_estatus(valor):
    return BADGES.get(_clave(valor), "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300")
