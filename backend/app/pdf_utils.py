from fpdf import FPDF


def _txt(valor: object) -> str:
    """Normaliza texto a latin-1 seguro para las fuentes estándar de FPDF."""
    s = str(valor if valor is not None else "")
    return s.encode("latin-1", "replace").decode("latin-1")


def generar_pdf_propuesta(curso: dict, propuesta: dict) -> bytes:
    """Genera el documento PDF de una propuesta de capacitación."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(
        0,
        10,
        _txt(f"Propuesta de Capacitacion - Version {propuesta['version']}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _txt("1. Datos de la Empresa y Curso"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        _txt(
            f"Empresa: {curso.get('empresa_nombre', '-')}\n"
            f"Contacto: {curso.get('contacto_nombre', '-')} ({curso.get('contacto_email', '-')})\n"
            f"Curso: {curso.get('nombre', '-')}\n"
            f"Descripcion: {curso.get('descripcion', '-')}\n"
            f"Participantes estimados: {curso.get('cantidad_participantes', '-')}\n"
            f"Fechas preferidas: {curso.get('fechas_preferidas', '-')}\n"
            f"Instancia Flowable: {curso.get('process_instance_id', '-')}"
        ),
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _txt("2. Detalle de la Propuesta"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        _txt(
            f"Version: {propuesta['version']}\n"
            f"Fechas propuestas: {propuesta.get('fechas_propuestas', '-')}\n"
            f"Presupuesto: ${propuesta.get('presupuesto', 0)}\n\n"
            f"Programa:\n{propuesta.get('programa', '-')}"
        ),
    )

    return bytes(pdf.output())


def generar_pdf_informe(curso: dict, informe_texto: str) -> bytes:
    """Genera el documento PDF del informe de resultados de un curso."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(
        0,
        10,
        _txt("Informe de Resultados del Curso"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _txt("1. Datos de la Empresa y Curso"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        _txt(
            f"Empresa: {curso.get('empresa_nombre', '-')}\n"
            f"Contacto: {curso.get('contacto_nombre', '-')} ({curso.get('contacto_email', '-')})\n"
            f"Curso: {curso.get('nombre', '-')}\n"
            f"Fechas: {curso.get('fechas') or curso.get('fechas_preferidas', '-')}\n"
            f"Instancia Flowable: {curso.get('process_instance_id', '-')}"
        ),
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _txt("2. Informe de Resultados"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, _txt(informe_texto or "Sin informe cargado."))

    return bytes(pdf.output())
