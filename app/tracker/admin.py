from django.contrib import admin

from .models import ImportBatch, Ticket, TicketHistory


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "categoria", "estatus", "avance", "asignado")
    list_filter = ("categoria", "estatus", "asignado")
    search_fields = ("codigo", "nombre", "descripcion")
    readonly_fields = ("creado_en", "actualizado_en")


@admin.register(TicketHistory)
class TicketHistoryAdmin(admin.ModelAdmin):
    list_display = ("ticket", "campo", "valor_anterior", "valor_nuevo", "origen", "creado_en")
    list_filter = ("origen", "campo")
    search_fields = ("ticket__codigo", "ticket__nombre")

    # El historico es auditoria: se consulta, no se edita.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("archivo", "creado_en", "filas_leidas", "creados", "actualizados", "sin_cambios")
    readonly_fields = [f.name for f in ImportBatch._meta.fields]

    def has_add_permission(self, request):
        return False
