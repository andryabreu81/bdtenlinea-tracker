from django.conf import settings
from django.db import models


class Ticket(models.Model):
    """
    Un proyecto, requerimiento o incidencia.

    Los campos salen 1:1 de las 9 columnas del archivo pendientes.xlsx.
    """

    PROYECTO = "proyecto"
    REQUERIMIENTO = "requerimiento"
    INCIDENCIA = "incidencia"

    CATEGORIAS = [
        (PROYECTO, "Proyecto"),
        (REQUERIMIENTO, "Requerimiento"),
        (INCIDENCIA, "Incidencia"),
    ]

    PREFIJOS = {PROYECTO: "PRY", REQUERIMIENTO: "REQ", INCIDENCIA: "INC"}

    # Estatus vistos en el archivo del 28-08-2026.
    ESTATUS = [
        ("Desarrollo", "Desarrollo"),
        ("Calidad", "Calidad"),
        ("Producción", "Producción"),
        ("Producción Controlado", "Producción Controlado"),
    ]

    # Campos cuyo cambio se guarda en el historico.
    CAMPOS_AUDITADOS = [
        "nombre",
        "fecha_solicitada",
        "funcional_solicitante",
        "descripcion",
        "avance",
        "asignado",
        "observacion",
        "estatus",
        "categoria",
    ]

    ETIQUETAS = {
        "nombre": "Nombre",
        "fecha_solicitada": "Fecha solicitada",
        "funcional_solicitante": "Funcional solicitante",
        "descripcion": "Descripción",
        "avance": "Porcentaje de avance",
        "asignado": "Asignado a",
        "observacion": "Observación",
        "estatus": "Estatus",
        "categoria": "Categoría",
    }

    # "Numero (Id Unico)" del archivo. Viene vacio, lo genera el sistema.
    codigo = models.CharField("Número de requerimiento", max_length=20, unique=True)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS, db_index=True)

    nombre = models.CharField("Nombre", max_length=500)
    fecha_solicitada = models.DateField("Fecha solicitada", null=True, blank=True)
    funcional_solicitante = models.CharField(
        "Funcional solicitante", max_length=255, blank=True, default=""
    )
    descripcion = models.TextField("Descripción", blank=True, default="")
    avance = models.PositiveSmallIntegerField("Porcentaje de avance", default=0)
    asignado = models.CharField(
        "Asignado a", max_length=255, blank=True, default="", db_index=True
    )
    observacion = models.TextField("Observación", blank=True, default="")
    estatus = models.CharField(max_length=50, default="Desarrollo", db_index=True)

    creado_en = models.DateTimeField(auto_now_add=True)
    # Clave del refresco automatico: la vista compara este campo
    # para saber si hay algo mas nuevo que lo que ve el navegador.
    actualizado_en = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["categoria", "codigo"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(avance__gte=0, avance__lte=100),
                name="avance_entre_0_y_100",
            ),
        ]
        indexes = [models.Index(fields=["categoria", "estatus"])]

    def __str__(self):
        return f"{self.codigo} · {self.nombre}"

    @classmethod
    def siguiente_codigo(cls, categoria):
        """PRY-001, PRY-002... Ordena por numero, no por texto."""
        prefijo = cls.PREFIJOS.get(categoria, "TKT")
        ultimo = (
            cls.objects.filter(codigo__startswith=f"{prefijo}-")
            .extra(select={"n": "CAST(SUBSTRING(codigo FROM 5) AS INTEGER)"})
            .order_by("-n")
            .first()
        )
        n = int(ultimo.codigo[4:]) + 1 if ultimo else 1
        return f"{prefijo}-{n:03d}"

    @property
    def incompleto(self):
        """Le faltan los campos que el archivo fuente no trae."""
        return not self.fecha_solicitada or not self.funcional_solicitante


class TicketHistory(models.Model):
    """
    Auditoria por campo: una fila por cada campo que cambio.
    Append-only, nunca se edita ni se borra.
    """

    CREACION = "creacion"
    EDICION = "edicion"
    IMPORTACION = "importacion"

    ORIGENES = [
        (CREACION, "Creación"),
        (EDICION, "Edición"),
        (IMPORTACION, "Importación"),
    ]

    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name="historial"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    campo = models.CharField(max_length=50)
    valor_anterior = models.TextField(blank=True, default="")
    valor_nuevo = models.TextField(blank=True, default="")
    origen = models.CharField(max_length=20, choices=ORIGENES, default=EDICION)
    archivo = models.CharField(max_length=255, blank=True, default="")
    creado_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name_plural = "Ticket histories"

    def __str__(self):
        return f"{self.ticket.codigo} · {self.campo}"

    @property
    def campo_label(self):
        return Ticket.ETIQUETAS.get(self.campo, self.campo)

    @property
    def autor(self):
        if self.usuario:
            return self.usuario.get_full_name() or self.usuario.username
        return "Importación automática" if self.origen == self.IMPORTACION else "Sistema"


class ImportBatch(models.Model):
    """Registro de cada archivo cargado: que entro, cuando y con que resultado."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    archivo = models.CharField(max_length=255)
    # Detecta que suban dos veces el mismo archivo sin cambios.
    hash = models.CharField(max_length=64, db_index=True)

    filas_leidas = models.PositiveIntegerField(default=0)
    creados = models.PositiveIntegerField(default=0)
    actualizados = models.PositiveIntegerField(default=0)
    sin_cambios = models.PositiveIntegerField(default=0)
    omitidos = models.PositiveIntegerField(default=0)

    detalle = models.JSONField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]
        verbose_name_plural = "Import batches"

    def __str__(self):
        return f"{self.archivo} · {self.creado_en:%d/%m/%Y %H:%M}"
