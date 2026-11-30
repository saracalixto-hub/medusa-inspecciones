import os
import requests
import gradio as gr
from datetime import datetime

# ============================================================
# MEDUSA INGENIERÍA INTELIGENTE
# CHECKLIST PREOPERACIONAL DE CAMIONETAS
# Almacenamiento: Google Sheets mediante Apps Script
# Interfaz: Gradio
# ============================================================

# ------------------------------------------------------------
# 1. CONFIGURACIÓN DE CONEXIÓN
# ------------------------------------------------------------

MEDUSA_URL = os.getenv("MEDUSA_URL", "").strip()
MEDUSA_TOKEN = os.getenv("MEDUSA_TOKEN", "").strip()
SUPERVISOR_PASSWORD = os.getenv("SUPERVISOR_PASSWORD", "").strip()

# ------------------------------------------------------------
# 2. LISTA DE INSPECCIÓN
# ------------------------------------------------------------

secciones = {
    "01. VERIFICACIÓN GENERAL": [
        "Verificación de luces",
        "Estado de carrocería (golpes o choques)",
        "Estado de vidrios",
        "Estado de neumáticos"
    ],
    "02. ELEMENTOS DE SEGURIDAD": [
        "Extintor",
        "Llaves y accesorios de levante",
        "Cinturones de seguridad",
        "Baliza",
        "Botiquín de primeros auxilios"
    ],
    "03. DOCUMENTACIÓN": [
        "Permiso de circulación",
        "Revisión técnica"
    ]
}

total_elementos = 11

lista_elementos = [
    elemento
    for elementos in secciones.values()
    for elemento in elementos
]

ENCABEZADOS = [
    "Fecha y hora", "Inspector", "Marca", "Patente",
    "Modelo", "Año", "Kilometraje", "Luces",
    "Carrocería", "Vidrios", "Neumáticos", "Extintor",
    "Llaves y accesorios", "Cinturones", "Baliza",
    "Botiquín", "Permiso de circulación", "Revisión técnica",
    "Observaciones", "Cumplimiento (%)", "Resultado"
]

# ------------------------------------------------------------
# 3. CONEXIÓN CON GOOGLE APPS SCRIPT
# ------------------------------------------------------------

def verificar_configuracion():
    if not MEDUSA_URL or not MEDUSA_TOKEN:
        raise RuntimeError(
            "Falta configurar MEDUSA_URL o MEDUSA_TOKEN "
            "en las variables de entorno de Render."
        )


def guardar_en_google_sheets(datos):
    verificar_configuracion()

    payload = {
        **datos,
        "token": MEDUSA_TOKEN
    }

    respuesta = requests.post(
        MEDUSA_URL,
        json=payload,
        timeout=40
    )

    respuesta.raise_for_status()
    resultado = respuesta.json()

    if not resultado.get("correcto"):
        raise RuntimeError(
            resultado.get("mensaje", "No se pudo guardar la inspección.")
        )

    return resultado.get(
        "mensaje",
        "Inspección guardada correctamente."
    )


def consultar_google_sheets():
    verificar_configuracion()

    respuesta = requests.get(
        MEDUSA_URL,
        params={"token": MEDUSA_TOKEN},
        timeout=40
    )

    respuesta.raise_for_status()
    resultado = respuesta.json()

    if not resultado.get("correcto"):
        raise RuntimeError(
            resultado.get("mensaje", "No se pudieron consultar los registros.")
        )

    return resultado.get("inspecciones", [])


# ------------------------------------------------------------
# 4. FUNCIÓN PARA PROCESAR Y GUARDAR LA INSPECCIÓN
# ------------------------------------------------------------

def procesar_inspeccion(
    inspector,
    marca,
    patente,
    modelo,
    anio,
    kilometraje,
    *datos_checklist
):
    respuestas = datos_checklist[:total_elementos]
    observaciones = datos_checklist[total_elementos:]

    # VALIDACIÓN DE DATOS GENERALES

    if not inspector or not inspector.strip():
        return "## ⚠️ Error\n\nIngrese el nombre del inspector responsable."

    if not marca or not marca.strip():
        return "## ⚠️ Error\n\nIngrese la marca del vehículo."

    if not patente or not patente.strip():
        return "## ⚠️ Error\n\nIngrese la patente del vehículo."

    if not modelo or not modelo.strip():
        return "## ⚠️ Error\n\nIngrese el modelo del vehículo."

    try:
        anio = int(anio)
        if anio < 1900 or anio > 2100:
            return "## ⚠️ Error\n\nIngrese un año válido entre 1900 y 2100."
    except (ValueError, TypeError):
        return "## ⚠️ Error\n\nEl año debe ser un número entero."

    try:
        kilometraje = float(kilometraje)
        if kilometraje < 0:
            return "## ⚠️ Error\n\nEl kilometraje no puede ser negativo."
    except (ValueError, TypeError):
        return "## ⚠️ Error\n\nIngrese un kilometraje numérico válido."

    # VALIDACIÓN DE LOS 11 PUNTOS

    if len(respuestas) != total_elementos:
        return "## ⚠️ Error\n\nNo se recibieron todos los puntos de inspección."

    for i, respuesta in enumerate(respuestas):
        if respuesta not in ["Cumple", "No cumple"]:
            return (
                "## ⚠️ Inspección incompleta\n\n"
                f"Debe responder el punto: **{i + 1}. "
                f"{lista_elementos[i]}**"
            )

    # OBSERVACIONES OBLIGATORIAS

    for i, respuesta in enumerate(respuestas):
        if respuesta == "No cumple":
            observacion = observaciones[i]

            if not observacion or not observacion.strip():
                return (
                    "## ⚠️ Observación requerida\n\n"
                    f"El punto **{lista_elementos[i]}** no cumple.\n\n"
                    "Debe ingresar una observación para continuar."
                )

    # CÁLCULO DE RESULTADOS

    cantidad_cumple = respuestas.count("Cumple")
    cantidad_no_cumple = respuestas.count("No cumple")
    porcentaje = (cantidad_cumple / total_elementos) * 100

    if cantidad_no_cumple == 0:
        resultado = "APTO"
        estado = "🟢"
    else:
        resultado = "NO APTO - REQUIERE REVISIÓN"
        estado = "🔴"

    # PREPARAR OBSERVACIONES PARA EL REGISTRO

    detalle_observaciones = []

    for i, respuesta in enumerate(respuestas):
        if respuesta == "No cumple":
            detalle_observaciones.append(
                f"{lista_elementos[i]}: {observaciones[i].strip()}"
            )

    texto_observaciones = " | ".join(detalle_observaciones)

    # CONSTRUIR DATOS PARA GOOGLE SHEETS

    datos = {
        "inspector": inspector.strip(),
        "marca": marca.strip(),
        "patente": patente.strip().upper(),
        "modelo": modelo.strip(),
        "anio": anio,
        "kilometraje": kilometraje,
        "luces": respuestas[0],
        "carroceria": respuestas[1],
        "vidrios": respuestas[2],
        "neumaticos": respuestas[3],
        "extintor": respuestas[4],
        "llaves": respuestas[5],
        "cinturones": respuestas[6],
        "baliza": respuestas[7],
        "botiquin": respuestas[8],
        "permiso_circulacion": respuestas[9],
        "revision_tecnica": respuestas[10],
        "observaciones": texto_observaciones,
        "cumplimiento": round(porcentaje, 2),
        "resultado": resultado
    }

    # GUARDAR ANTES DE CONFIRMAR AL INSPECTOR

    try:
        mensaje_guardado = guardar_en_google_sheets(datos)
    except Exception as error:
        return (
            "## ⚠️ No se pudo guardar la inspección\n\n"
            "La inspección fue validada, pero no se confirmó su "
            "almacenamiento en Google Sheets.\n\n"
            f"**Detalle técnico:** {str(error)}\n\n"
            "No vuelva a enviarla hasta comprobar si se registró "
            "en la hoja de cálculo."
        )

    # CONSTRUCCIÓN DEL INFORME

    informe = f"""
# INFORME DE INSPECCIÓN PREOPERACIONAL

---

## {estado} RESULTADO: {resultado}

### RESUMEN DE CUMPLIMIENTO

| Indicador | Resultado |
|---|---:|
| Total de puntos inspeccionados | {total_elementos} |
| Cumple | {cantidad_cumple} |
| No cumple | {cantidad_no_cumple} |
| Porcentaje de cumplimiento | **{porcentaje:.2f}%** |

---

## DATOS DEL INSPECTOR

- **Responsable:** {inspector}

## DATOS DEL VEHÍCULO

- **Marca:** {marca}
- **Patente:** {patente.strip().upper()}
- **Modelo:** {modelo}
- **Año:** {anio}
- **Kilometraje:** {kilometraje:,.0f} km

---

## DETALLE DE LA INSPECCIÓN
"""

    contador = 0

    for nombre_seccion, elementos in secciones.items():
        informe += f"\n### {nombre_seccion}\n\n"

        for elemento in elementos:
            respuesta = respuestas[contador]
            observacion = observaciones[contador]

            if respuesta == "Cumple":
                informe += f"- 🟢 **{elemento}:** Cumple\n"
            else:
                informe += (
                    f"- 🔴 **{elemento}:** No cumple\n"
                    f"  - **Observación:** {observacion}\n"
                )

            contador += 1

    informe += "\n---\n"

    if resultado == "APTO":
        informe += (
            "\n### 🟢 VEHÍCULO APTO\n\n"
            "El vehículo cumple con todos los puntos "
            "establecidos en la inspección preoperacional."
        )
    else:
        informe += (
            "\n### 🔴 VEHÍCULO NO APTO - REQUIERE REVISIÓN\n\n"
            "Se identificaron incumplimientos durante la inspección. "
            "El vehículo requiere revisión antes de su utilización."
        )

    informe += (
        "\n\n---\n"
        f"**Registro digital:** {mensaje_guardado}"
    )

    return informe


# ------------------------------------------------------------
# 5. FUNCIONES DEL PANEL DEL SUPERVISOR
# ------------------------------------------------------------

def actualizar_panel(contrasena):
    # La consulta de registros queda bloqueada si no existe una clave
    # configurada en Render o si la contraseña ingresada es incorrecta.
    if not SUPERVISOR_PASSWORD:
        return (
            "### ⚠️ Panel no configurado",
            [],
            "El administrador debe configurar SUPERVISOR_PASSWORD en Render."
        )

    if not contrasena or contrasena != SUPERVISOR_PASSWORD:
        return (
            "### 🔒 Acceso denegado",
            [],
            "Contraseña incorrecta. No se consultaron ni mostraron registros."
        )

    try:
        registros = consultar_google_sheets()

        total = len(registros)
        aptos = sum(
            1 for r in registros
            if str(r.get("Resultado", "")).strip() == "APTO"
        )
        no_aptos = sum(
            1 for r in registros
            if str(r.get("Resultado", "")).strip()
            == "NO APTO - REQUIERE REVISIÓN"
        )

        promedio = 0

        if total:
            valores = [
                float(r.get("Cumplimiento (%)", 0) or 0)
                for r in registros
            ]
            promedio = sum(valores) / total

        resumen = f"""
### RESUMEN GENERAL

| Indicador | Cantidad |
|---|---:|
| Inspecciones registradas | **{total}** |
| Vehículos APTO | **{aptos}** |
| Vehículos NO APTO | **{no_aptos}** |
| Cumplimiento promedio | **{promedio:.2f}%** |
"""

        tabla = [
            [registro.get(campo, "") for campo in ENCABEZADOS]
            for registro in reversed(registros)
        ]

        mensaje = (
            f"Consulta actualizada correctamente. "
            f"Se encontraron {total} inspecciones."
        )

        return resumen, tabla, mensaje

    except Exception as error:
        return (
            "### ⚠️ No se pudieron consultar los registros",
            [],
            f"Error de consulta: {str(error)}"
        )


# ------------------------------------------------------------
# 6. DISEÑO VISUAL CORPORATIVO
# ------------------------------------------------------------

css = """
.gradio-container {
    background-color: #e8e9eb !important;
    font-family: Arial, sans-serif !important;
}

.main-container {
    max-width: 1150px !important;
    margin: auto !important;
}

.header-minero {
    background: linear-gradient(120deg, #151515, #333333);
    border-left: 8px solid #f5c400;
    border-radius: 12px;
    padding: 28px;
    color: white;
    margin-bottom: 22px;
}

.header-minero h1 {
    color: #ffffff !important;
    font-size: 28px !important;
    font-weight: 800 !important;
    margin-bottom: 8px !important;
}

.header-minero p {
    color: #dddddd !important;
    font-size: 14px;
    margin: 0;
}

.info-card {
    background: #ffffff !important;
    border: 1px solid #d4d4d4 !important;
    border-radius: 12px !important;
    padding: 18px !important;
    margin-bottom: 15px !important;
}

.section-title {
    background: #252525;
    color: #ffffff !important;
    padding: 14px 18px;
    border-left: 6px solid #f5c400;
    border-radius: 8px;
    margin-top: 18px;
    margin-bottom: 12px;
    font-size: 17px;
    font-weight: bold;
}

.inspection-card {
    background: #ffffff !important;
    border: 1px solid #d8d8d8 !important;
    border-radius: 10px !important;
    padding: 12px 16px !important;
    margin-bottom: 9px !important;
}

label {
    font-weight: 600 !important;
}

.primary-button {
    background: #f5c400 !important;
    color: #171717 !important;
    border: none !important;
    font-weight: 800 !important;
    border-radius: 9px !important;
    min-height: 52px !important;
    font-size: 16px !important;
}

.primary-button:hover {
    background: #dfb300 !important;
}

input, textarea {
    border-radius: 7px !important;
}

.result-card {
    background: #ffffff !important;
    border: 2px solid #f5c400 !important;
    border-radius: 12px !important;
    padding: 20px !important;
}

.footer-minero {
    text-align: center;
    color: #777777;
    font-size: 12px;
    padding: 18px;
}
"""


# ------------------------------------------------------------
# 7. CONSTRUCCIÓN DE LA INTERFAZ
# ------------------------------------------------------------

with gr.Blocks(
    theme=gr.themes.Base(
        primary_hue="amber",
        neutral_hue="slate"
    ),
    css=css,
    title="MEDUSA | Inspección Preoperacional"
) as demo:

    with gr.Column(elem_classes=["main-container"]):

        gr.HTML("""
        <div class="header-minero">
            <h1>🛻 MEDUSA | CHECKLIST PREOPERACIONAL</h1>
            <p>
                SISTEMA DE CONTROL E INSPECCIÓN DE VEHÍCULOS
                <br>
                OPERACIONES MINERAS | SEGURIDAD Y PREVENCIÓN
            </p>
        </div>
        """)

        with gr.Tabs():

            # =================================================
            # PESTAÑA 1: INSPECCIÓN
            # =================================================

            with gr.Tab("📝 Registro de inspección"):

                gr.Markdown(
                    "### REGISTRO DE INSPECCIÓN\n"
                    "Complete los datos del responsable y del vehículo."
                )

                with gr.Group(elem_classes=["info-card"]):
                    gr.Markdown("### 👷 DATOS DEL INSPECTOR")

                    inspector = gr.Textbox(
                        label="Nombre del inspector responsable",
                        placeholder="Ingrese nombre completo"
                    )

                with gr.Group(elem_classes=["info-card"]):
                    gr.Markdown("### 🚙 IDENTIFICACIÓN DEL VEHÍCULO")

                    with gr.Row():
                        marca = gr.Textbox(
                            label="Marca",
                            placeholder="Ej. Toyota"
                        )
                        patente = gr.Textbox(
                            label="Patente",
                            placeholder="Ej. AB-CD-12"
                        )

                    with gr.Row():
                        modelo = gr.Textbox(
                            label="Modelo",
                            placeholder="Ej. Hilux"
                        )
                        anio = gr.Textbox(
                            label="Año",
                            placeholder="Ej. 2024"
                        )
                        kilometraje = gr.Textbox(
                            label="Kilometraje",
                            placeholder="Ej. 45000"
                        )

                gr.Markdown("---")
                gr.Markdown("## LISTA DE VERIFICACIÓN")

                gr.Markdown(
                    "Seleccione una respuesta para cada punto. "
                    "Si selecciona **No cumple**, aparecerá un campo "
                    "para registrar la observación."
                )

                radios = []
                observaciones = []
                numero = 0

                for nombre_seccion, elementos in secciones.items():

                    gr.HTML(
                        f'<div class="section-title">'
                        f'{nombre_seccion}</div>'
                    )

                    for elemento in elementos:
                        numero += 1

                        with gr.Group(
                            elem_classes=["inspection-card"]
                        ):
                            gr.Markdown(
                                f"**{numero:02d}. {elemento}**"
                            )

                            radio = gr.Radio(
                                choices=["Cumple", "No cumple"],
                                value=None,
                                label="Estado de inspección",
                                interactive=True
                            )

                            observacion = gr.Textbox(
                                label="Observación del incumplimiento",
                                placeholder=(
                                    "Describa la condición encontrada..."
                                ),
                                lines=2,
                                visible=False
                            )

                            radio.change(
                                fn=lambda respuesta: gr.update(
                                    visible=(respuesta == "No cumple")
                                ),
                                inputs=radio,
                                outputs=observacion
                            )

                            radios.append(radio)
                            observaciones.append(observacion)

                gr.Markdown("---")

                boton = gr.Button(
                    "FINALIZAR INSPECCIÓN Y GUARDAR",
                    variant="primary",
                    elem_classes=["primary-button"]
                )

                resultado = gr.Markdown(
                    "El informe aparecerá aquí una vez finalizada "
                    "la inspección.",
                    elem_classes=["result-card"]
                )

                entradas = [
                    inspector,
                    marca,
                    patente,
                    modelo,
                    anio,
                    kilometraje
                ] + radios + observaciones

                boton.click(
                    fn=procesar_inspeccion,
                    inputs=entradas,
                    outputs=resultado
                )

            # =================================================
            # PESTAÑA 2: PANEL DEL SUPERVISOR
            # =================================================

            with gr.Tab("📊 Panel del supervisor"):

                gr.Markdown("""
                ## PANEL DE CONTROL DE INSPECCIONES

                Consulte los registros almacenados en Google Sheets.
                """)
                
                gr.Markdown(
                    "🔐 **Acceso exclusivo para supervisión.** "
                    "Ingrese la contraseña autorizada para consultar "
                    "los registros de inspección."
                )

                supervisor_password = gr.Textbox(
                    label="Contraseña del supervisor",
                    placeholder="Ingrese la contraseña",
                    type="password"
                )

                boton_actualizar = gr.Button(
                    "VERIFICAR ACCESO Y ACTUALIZAR REGISTROS",
                    variant="primary",
                    elem_classes=["primary-button"]
                )

                resumen_panel = gr.Markdown(
                    "El historial permanecerá oculto hasta validar "
                    "la contraseña del supervisor."
                )

                tabla_panel = gr.Dataframe(
                    headers=ENCABEZADOS,
                    value=[],
                    interactive=False,
                    wrap=True,
                    label="Historial de inspecciones"
                )

                estado_panel = gr.Markdown(
                    "Los registros aparecerán aquí."
                )

                boton_actualizar.click(
                    fn=actualizar_panel,
                    inputs=[supervisor_password],
                    outputs=[
                        resumen_panel,
                        tabla_panel,
                        estado_panel
                    ]
                )

        gr.HTML("""
        <div class="footer-minero">
            MEDUSA INGENIERÍA INTELIGENTE |
            CONTROL VEHICULAR Y SEGURIDAD OPERACIONAL
        </div>
        """)


# ------------------------------------------------------------
# 8. EJECUCIÓN PARA RENDER
# ------------------------------------------------------------

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", 7860))
    )
