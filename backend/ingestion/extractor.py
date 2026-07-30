import io
import os
import re
import unicodedata
import pdfplumber
from docx import Document as DocxDocument


# ── NORMALIZACIÓN ─────────────────────────────────────────────────────────────

def _norm(texto: str) -> str:
    return unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode("ascii").strip()


# ── OCR (carga lazy para no penalizar el arranque) ────────────────────────────

_ocr_reader = None

def _get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is None:
        import easyocr
        _ocr_reader = easyocr.Reader(["es", "en"], gpu=False, verbose=False)
    return _ocr_reader


# ── EXTRACCIÓN DE TEXTO ───────────────────────────────────────────────────────

def extraer_texto(ruta: str) -> tuple[str, bool]:
    """Retorna (texto, es_escaneo)."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".pdf":
        return _extraer_pdf(ruta)
    elif ext == ".docx":
        return _extraer_docx(ruta), False
    return "", True


def _extraer_pdf(ruta: str) -> tuple[str, bool]:
    paginas_digitales = []
    indices_sin_texto = []

    try:
        with pdfplumber.open(ruta) as pdf:
            for i, page in enumerate(pdf.pages):
                texto = page.extract_text()
                if texto and len(texto.strip()) >= 30:
                    paginas_digitales.append(texto)
                elif i < 3:
                    # Solo encola para OCR las primeras 3 páginas sin texto
                    indices_sin_texto.append(i)
    except Exception:
        return "", True

    texto_digital = "\n".join(paginas_digitales).strip()

    # Si ya hay suficiente texto digital no hacemos OCR
    if len(texto_digital) >= 100:
        return texto_digital, False

    # Aplicar OCR solo a páginas que lo necesitan
    if indices_sin_texto:
        texto_ocr = _extraer_paginas_ocr(ruta, indices_sin_texto)
        texto_final = "\n".join(filter(None, [texto_digital, texto_ocr])).strip()
        return texto_final, len(texto_final) < 50

    return texto_digital, len(texto_digital) < 50


def _extraer_paginas_ocr(ruta: str, indices: list) -> str:
    try:
        import fitz
        import numpy as np
        from PIL import Image
    except ImportError:
        print("  [OCR]     pymupdf no instalado — omitiendo OCR", flush=True)
        return ""

    try:
        print(f"  [OCR]     Procesando {len(indices)} página(s) escaneada(s)...", flush=True)
        reader = _get_ocr_reader()
        doc = fitz.open(ruta)
        textos = []

        for i in indices:
            if i >= len(doc):
                continue
            page = doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), colorspace=fitz.csRGB)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img_array = np.array(img)
            resultados = reader.readtext(img_array, detail=0, paragraph=True)
            if resultados:
                textos.append("\n".join(resultados))
            print(f"  [OCR]     Página {i + 1} lista ({len(resultados)} bloques)", flush=True)

        doc.close()
        resultado = "\n\n".join(textos).strip()
        print(f"  [OCR]     Total: {len(resultado)} caracteres extraídos", flush=True)
        return resultado
    except Exception as e:
        print(f"  [OCR]     Error: {e}", flush=True)
        return ""


def _extraer_docx(ruta: str) -> str:
    try:
        doc = DocxDocument(ruta)
        partes = [p.text for p in doc.paragraphs if p.text.strip()]
        for tabla in doc.tables:
            for fila in tabla.rows:
                for celda in fila.cells:
                    if celda.text.strip():
                        partes.append(celda.text.strip())
        return "\n".join(partes)
    except Exception:
        return ""


# ── EXTRACCIÓN DE NOMBRE ──────────────────────────────────────────────────────

# Una sola lista; se usa startswith para todos
_IGNORAR_PREFIJOS = {
    "hoja de vida", "curriculum", "cv ",
    "datos personales", "informacion personal",
    "perfil", "objetivo", "resumen", "presentacion",
    "experiencia", "educacion", "estudios realizados", "estudios",
    "formacion", "habilidades", "referencias", "contacto",
    "datos de contacto", "telefono", "celular", "email",
    "correo", "fecha de nacimiento", "estado civil",
    "nacionalidad", "direccion", "actualizado",
    "universidad", "institucion", "corporacion", "empresa",
    "colegio", "fundacion", "politecnico", "sena", "escuela",
    "grupo", "cl ", "cra ", "carrera ", "calle ", "av ",
    "avenida", "barrio", "ciudad", "municipio", "departamento",
    "bachiller", "tecnico", "tecnologo", "ingeniero", "ingeniera",
    "administrador", "licenciado", "licenciada", "titulo", "grado",
    "tecnica", "profesional",
    "coordinador", "director", "jefe", "gerente", "asistente",
    "auxiliar", "supervisor", "analista", "operario", "asesor",
    "ejecutivo", "representante", "consultor", "especialista",
    "referencia", "logros", "competencias", "aptitudes",
    "idiomas", "certificados", "certificaciones",
}

# Palabras que jamás aparecen en un nombre de persona
_PALABRAS_NO_NOMBRE = {
    "traje", "formal", "informal", "cargo", "perfil", "foto",
    "imagen", "pagina", "page", "hoja", "vida", "actualizado",
    "colombia", "bogota", "medellin", "cali", "barranquilla",
    "bucaramanga", "cartagena", "cucuta", "pereira", "manizales",
}


def extraer_nombre_de_texto(texto: str) -> str | None:
    if not texto or len(texto) < 20:
        return None

    # 1. Buscar patrón explícito "Nombre: ..." o "Nombre completo: ..."
    m = re.search(r"nombre(?:\s+completo)?\s*[:–\-]\s*([A-ZÁÉÍÓÚÑÜ][a-záéíóúñü]+(?:\s+[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü]+){1,4})", texto)
    if m:
        return m.group(1).strip().title()

    lineas = [l.strip() for l in texto.split("\n") if l.strip()]

    for linea in lineas[:30]:
        norm = _norm(linea)

        # Ignorar por prefijos (cubre exacto y frases que empiezan con esa palabra)
        if any(norm.startswith(ig) for ig in _IGNORAR_PREFIJOS):
            continue
        # Ignorar si contiene @, :, http, /
        if re.search(r"[@:/\\]", linea):
            continue
        # Ignorar si tiene demasiados números
        if sum(1 for c in linea if c.isdigit()) > 2:
            continue
        # Ignorar si tiene palabra terminada en guión (patrón ciudad: "Soledad- Atlántico")
        if re.search(r"\w+-\s", linea):
            continue

        palabras = linea.split()
        if not (2 <= len(palabras) <= 5):
            continue

        # Ninguna palabra debe ser una no-nombre conocida
        if any(_norm(p) in _PALABRAS_NO_NOMBRE for p in palabras):
            continue

        # Al menos 85% del contenido son letras y espacios
        letras = sum(1 for c in linea if c.isalpha() or c.isspace())
        if letras / len(linea) < 0.85:
            continue

        # Al menos la mitad de las palabras inician con mayúscula
        con_mayuscula = sum(1 for p in palabras if p and p[0].isupper())
        if con_mayuscula / len(palabras) >= 0.5:
            return linea.title()

    return None


# ── EXTRACCIÓN DE CIUDAD ─────────────────────────────────────────────────────

_PATRONES_CIUDAD_EXPLICITA = [
    r"ciudad\s*[:–\-]\s*([A-ZÁÉÍÓÚÑÜ][^\n\r,;]{2,35})",
    r"municipio\s*[:–\-]\s*([A-ZÁÉÍÓÚÑÜ][^\n\r,;]{2,35})",
    r"localidad\s*[:–\-]\s*([A-ZÁÉÍÓÚÑÜ][^\n\r,;]{2,35})",
    r"resid[ei](?:ncia|ente)?\s+en\s+([A-ZÁÉÍÓÚÑÜ][^\n\r,;]{2,35})",
]


def extraer_ciudad(texto: str, municipios_norm: dict) -> str | None:
    """
    municipios_norm: {nombre_normalizado: NOMBRE_ORIGINAL_EN_BD}
    Busca el municipio del candidato en las primeras 50 líneas del CV.
    """
    if not texto or not municipios_norm:
        return None

    texto_busqueda = _cortar_en_referencias(texto)

    # 1. Patrones explícitos "Ciudad: Barranquilla", etc.
    for patron in _PATRONES_CIUDAD_EXPLICITA:
        m = re.search(patron, texto_busqueda, re.IGNORECASE)
        if m:
            candidato = _norm(m.group(1).strip().split()[0])  # Primera palabra
            # Buscar coincidencia parcial (la ciudad puede estar seguida de " - Atlántico")
            for mun_norm, mun_orig in municipios_norm.items():
                if mun_norm == candidato or texto_busqueda.lower().startswith(mun_norm, 0):
                    return mun_orig
            # Coincidencia directa de toda la frase capturada
            frase_norm = _norm(m.group(1).strip())
            if frase_norm in municipios_norm:
                return municipios_norm[frase_norm]

    # 2. Scan de las primeras 50 líneas con contexto de dirección
    # Indicadores de que la línea contiene una dirección
    _INDICADORES_DIR = re.compile(
        r"\b(cr|cra|carrera|cl|calle|av|avenida|diag|diagonal|barrio|brio|vda|vereda|"
        r"corregimiento|manzana|mz|bloque|bl|piso|apto|ap|local|torre|conj|conjunto|"
        r"urb|urbaniz|ciudad|municipio)\b|\#|\d{1,3}[-\s]\d{1,3}",
        re.IGNORECASE,
    )
    lineas = texto_busqueda.split("\n")
    for i, linea in enumerate(lineas[:50]):
        if i < 3:
            # Las 3 primeras líneas suelen contener el nombre del candidato
            continue
        norm_linea = _norm(linea)
        # Exigir contexto de dirección para evitar falsos positivos con apellidos
        tiene_contexto = bool(_INDICADORES_DIR.search(linea))
        for mun_norm, mun_orig in municipios_norm.items():
            if len(mun_norm) < 4:
                continue
            if re.search(r"(?<![a-z])" + re.escape(mun_norm) + r"(?![a-z])", norm_linea):
                # Municipios largos (>= 7 chars) se aceptan sin contexto de dirección
                # Municipios cortos requieren que la línea parezca una dirección
                if len(mun_norm) >= 7 or tiene_contexto:
                    return mun_orig

    return None


# ── EXTRACCIÓN DE TELÉFONO ────────────────────────────────────────────────────

# Encabezados que marcan el inicio de una sección de referencias
_PATRONES_INICIO_REF = [
    r"(?im)^\s*referencias?\s+laborales?\s*$",
    r"(?im)^\s*referencias?\s+personales?\s*$",
    r"(?im)^\s*referencia\s+laboral\s*$",
    r"(?im)^\s*referencias?\s+comerciales?\s*$",
    r"(?im)^\s*referencias?\s*$",
]


def _cortar_en_referencias(texto: str) -> str:
    """Retorna el texto hasta el inicio de la sección de referencias (excluida)."""
    primera_pos = len(texto)
    for patron in _PATRONES_INICIO_REF:
        m = re.search(patron, texto)
        if m and m.start() < primera_pos:
            primera_pos = m.start()
    return texto[:primera_pos]


def _normalizar_telefono(raw: str) -> str | None:
    """Convierte cualquier formato detectado a 57XXXXXXXXXX (12 dígitos, sin + ni espacios)."""
    digits = re.sub(r"[^\d]", "", raw)
    if len(digits) == 10 and digits.startswith("3"):
        return "57" + digits
    if len(digits) == 12 and digits.startswith("57"):
        return digits
    return None


def extraer_telefono(texto: str) -> str | None:
    if not texto:
        return None

    # Excluir sección de referencias antes de buscar
    texto_busqueda = _cortar_en_referencias(texto)

    sep = r"[\s\.\-]?"

    patrones = [
        # +57 (3XX) XXX-XXXX
        r"\+57\s*\(\s*3\d{2}\s*\)\s*(?:\d[\s\.\-]?){6}\d",
        # +57 número móvil sin paréntesis
        r"\+57" + sep + r"3\d{2}" + sep + r"\d{3}" + sep + r"\d{4}",
        # (3XX) + 7 dígitos con separadores opcionales
        r"\(\s*3\d{2}\s*\)\s*(?:\d[\s\.\-]?){6}\d",
        # 3XX-XXX-XX-XX  (agrupación 3-3-2-2, ej: 300-424-04-29)
        r"(?<!\d)3\d{2}[\s\.\-]\d{3}[\s\.\-]\d{2}[\s\.\-]\d{2}(?!\d)",
        # 10 dígitos que inician con 3 (agrupación 3-3-4)
        r"(?<!\d)3\d{2}" + sep + r"\d{3}" + sep + r"\d{4}(?!\d)",
    ]

    for patron in patrones:
        m = re.search(patron, texto_busqueda)
        if m:
            resultado = _normalizar_telefono(m.group(0))
            if resultado:
                return resultado

    return None


# ── LIMPIEZA DE NOMBRE DESDE ARCHIVO ─────────────────────────────────────────

def limpiar_nombre(nombre_archivo: str) -> str:
    sin_ext = os.path.splitext(nombre_archivo)[0]
    partes = sin_ext.split(" — ")
    candidato_raw = partes[-1] if len(partes) >= 3 else sin_ext

    prefijos = [
        r"^Copia\s+de\s+",
        r"^HOJA\s+DE\s+VIDA\s+DE\s+",
        r"^HOJA\s+DE\s+VIDA\s+",
        r"^HV\s+DE\s+",
        r"^HV\s+",
        r"^CV[_\-\s]+",
        r"^CV(?=[A-ZÁÉÍÓÚÑÜ])",
    ]
    nombre = candidato_raw
    for patron in prefijos:
        nombre = re.sub(patron, "", nombre, flags=re.IGNORECASE)

    nombre = re.sub(r"[_\-]+", " ", nombre)
    nombre = re.sub(r"\d{8}_\d{6}_\d{4}", "", nombre)
    nombre = re.sub(r"\s*\(\d+\)\s*$", "", nombre)
    nombre = re.sub(r"\s*\d+\s*$", "", nombre)
    nombre = re.sub(r"\s+(Actualizado|Actualizada|Nuevo|Nueva|V\d)\s*$", "", nombre, flags=re.IGNORECASE)

    resultado = nombre.strip().title()
    # Si lo que queda es solo dígitos (cédula) o muy corto, no sirve como nombre
    if not resultado or resultado.replace(" ", "").isdigit() or len(resultado) < 4:
        return "Sin nombre"
    return resultado
