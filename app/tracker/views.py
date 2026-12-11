import os
import tempfile
from collections import Counter, defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ImportForm, TicketForm
from .importer import aplicar_cambios, importar
from .models import ImportBatch, Ticket, TicketHistory


def _ultimo_movimiento():
    """
    Marca de tiempo del registro mas nuevo de la base.

    Es la clave del refresco: el navegador guarda este valor y pregunta
    cada tanto si cambio. Si cambio, hay datos nuevos cargados por otra
    estacion de trabajo y el dashboard se actualiza.
    """
    ts = Ticket.objects.aggregate(m=Max("actualizado_en"))["m"]
    return ts.isoformat() if ts else ""


def _estatus_disponibles():
    """
    Estatus presentes en la base, sin repetir, con su conteo.

    Ojo con el .order_by() vacio: el modelo define Meta.ordering, y Django
    agrega esas columnas al SELECT para poder ordenar. Eso rompe el DISTINCT
    porque el motor compara la fila entera, no solo el estatus:

        SELECT DISTINCT estatus, categoria, codigo ...   <- codigo es unico,
                                                            ninguna fila se
                                                            descarta

    Con order_by() se limpia el orden heredado y el DISTINCT vuelve a
    aplicarse sobre la unica columna que interesa.
    """
    conteos = dict(
        Ticket.objects.order_by()
        .values_list("estatus")
        .annotate(n=Count("id"))
        .values_list("estatus", "n")
    )

    # Orden por flujo de trabajo (Desarrollo -> Calidad -> Produccion),
    # no alfabetico: asi el desplegable sigue el avance real del trabajo.
    orden = {nombre: i for i, (nombre, _) in enumerate(Ticket.ESTATUS)}

    return [
        {"valor": nombre, "total": total}
        for nombre, total in sorted(
            conteos.items(),
            # Un estatus no catalogado va al final, ordenado por nombre.
            key=lambda par: (orden.get(par[0], len(orden)), par[0]),
        )
    ]


def _metricas():
    """Todo lo que alimenta los graficos, calculado en la base de datos."""
    qs = Ticket.objects.all()
    total = qs.count()

    if total == 0:
        return {
            "total": 0,
            "avance_general": 0,
            "por_categoria": [],
            "por_estatus": [],
            "por_asignado": [],
            "incompletos": 0,
            "sin_asignar": 0,
        }

    por_categoria = [
        {
            "clave": row["categoria"],
            "label": dict(Ticket.CATEGORIAS).get(row["categoria"], row["categoria"]),
            "total": row["total"],
            "avance": round(row["avance"] or 0),
        }
        for row in qs.values("categoria")
        .annotate(total=Count("id"), avance=Avg("avance"))
        .order_by("categoria")
    ]

    por_estatus = [
        {"label": row["estatus"], "total": row["total"]}
        for row in qs.values("estatus").annotate(total=Count("id")).order_by("-total")
    ]

    # Carga de trabajo por persona. Un ticket puede venir con varios
    # responsables separados por guion ("HA - MLM - Banco"): se cuenta
    # para cada uno, porque la carga es compartida.
    carga = defaultdict(lambda: {"total": 0, "suma": 0})
    for asignado, avance in qs.values_list("asignado", "avance"):
        nombres = [n.strip() for n in (asignado or "").split("-") if n.strip()]
        for nombre in nombres or ["Sin asignar"]:
            carga[nombre]["total"] += 1
            carga[nombre]["suma"] += avance

    por_asignado = sorted(
        (
            {
                "label": nombre,
                "total": d["total"],
                "avance": round(d["suma"] / d["total"]),
            }
            for nombre, d in carga.items()
        ),
        key=lambda x: (-x["total"], x["label"]),
    )

    incompletos = sum(
        1
        for f, s in qs.values_list("fecha_solicitada", "funcional_solicitante")
        if not f or not s
    )

    return {
        "total": total,
        "avance_general": round(qs.aggregate(a=Avg("avance"))["a"] or 0),
        "por_categoria": por_categoria,
        "por_estatus": por_estatus,
        "por_asignado": por_asignado,
        "incompletos": incompletos,
        "sin_asignar": qs.filter(asignado="").count(),
    }


@login_required
def dashboard(request):
    """Pantalla principal: metricas, graficos y tabla resumen."""
    tickets = Ticket.objects.all()

    categoria = request.GET.get("categoria", "")
    estatus = request.GET.get("estatus", "")
    buscar = request.GET.get("q", "").strip()

    if categoria:
        tickets = tickets.filter(categoria=categoria)
    if estatus:
        tickets = tickets.filter(estatus=estatus)
    if buscar:
        tickets = tickets.filter(nombre__icontains=buscar)

    contexto = {
        "metricas": _metricas(),
        "tickets": tickets.order_by("categoria", "codigo"),
        "categorias": Ticket.CATEGORIAS,
        "estatus_lista": _estatus_disponibles(),
        "filtros": {"categoria": categoria, "estatus": estatus, "q": buscar},
        "ultimo_movimiento": _ultimo_movimiento(),
        "ultima_carga": ImportBatch.objects.first(),
        "form": TicketForm(),
        "import_form": ImportForm(),
    }
    return render(request, "tracker/dashboard.html", contexto)


@login_required
def ticket_detalle(request, pk):
    """
    Contenido del panel "Ver detalle". Se pide por AJAX y se inyecta
    en el modal, asi la tabla no carga las descripciones largas de entrada.
    """
    ticket = get_object_or_404(Ticket, pk=pk)
    return render(
        request,
        "tracker/_detalle.html",
        {"t": ticket, "historial": ticket.historial.select_related("usuario")[:30]},
    )


@login_required
def ticket_crear(request):
    if request.method != "POST":
        return redirect("dashboard")

    form = TicketForm(request.POST)
    if not form.is_valid():
        messages.error(request, f"Revisá los datos: {form.errors.as_text()}")
        return redirect("dashboard")

    ticket = form.save(commit=False)
    ticket.codigo = Ticket.siguiente_codigo(ticket.categoria)
    ticket.save()

    from .importer import _registrar_creacion

    _registrar_creacion(ticket, request.user)
    messages.success(request, f"Registro {ticket.codigo} creado.")
    return redirect("dashboard")


@login_required
def ticket_editar(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)

    if request.method == "GET":
        return render(
            request,
            "tracker/_form.html",
            {"form": TicketForm(instance=ticket), "ticket": ticket},
        )

    form = TicketForm(request.POST, instance=Ticket(pk=ticket.pk))
    if not form.is_valid():
        messages.error(request, f"Revisá los datos: {form.errors.as_text()}")
        return redirect("dashboard")

    # Se pasa por aplicar_cambios (no form.save) para que cada campo
    # modificado quede registrado en el historico con su autor.
    cambios = aplicar_cambios(ticket, form.cleaned_data, request.user)
    messages.success(
        request,
        f"{ticket.codigo}: {cambios} campo(s) actualizado(s)."
        if cambios
        else f"{ticket.codigo}: sin cambios.",
    )
    return redirect("dashboard")


@login_required
@require_POST
def importar_archivo(request):
    """Carga el .xlsx/.docx semanal y sincroniza los registros."""
    form = ImportForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, form.errors.get("archivo", ["Archivo inválido."])[0])
        return redirect("dashboard")

    subido = form.cleaned_data["archivo"]
    sufijo = os.path.splitext(subido.name)[1]

    with tempfile.NamedTemporaryFile(delete=False, suffix=sufijo) as tmp:
        for chunk in subido.chunks():
            tmp.write(chunk)
        ruta = tmp.name

    try:
        batch = importar(ruta, subido.name, request.user)
        messages.success(
            request,
            f"{subido.name}: {batch.creados} creados, {batch.actualizados} actualizados, "
            f"{batch.sin_cambios} sin cambios, {batch.omitidos} omitidos.",
        )
    except Exception as exc:
        messages.error(request, f"No se pudo procesar el archivo: {exc}")
    finally:
        os.unlink(ruta)

    return redirect("dashboard")


@login_required
def api_ultimo(request):
    """
    Endpoint liviano de refresco. Devuelve solo la marca del ultimo
    movimiento y los totales; el navegador lo consulta cada 15 segundos
    y recarga la pantalla unicamente si detecta datos mas nuevos.
    """
    metricas = _metricas()
    return JsonResponse(
        {
            "ultimo_movimiento": _ultimo_movimiento(),
            "total": metricas["total"],
            "avance_general": metricas["avance_general"],
        }
    )
