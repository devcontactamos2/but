"""
Crea las tablas de autenticación e inserta datos iniciales si no existen.
Se llama automáticamente al arrancar el servidor.
"""
from db.database import get_connection
from auth.manager import hash_password, PERMISOS_DISPONIBLES, PERMISOS_POR_PERFIL


def _migrar_nombre_norm():
    """Agrega la columna nombre_norm a candidatos si no existe y la puebla."""
    import unicodedata
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            try:
                cur.execute("ALTER TABLE candidatos ADD COLUMN nombre_norm VARCHAR(200) DEFAULT ''")
                conn.commit()
            except Exception:
                pass  # ya existe

            try:
                cur.execute("CREATE INDEX idx_cand_nombre_norm ON candidatos(nombre_norm)")
                conn.commit()
            except Exception:
                pass  # ya existe

            cur.execute("SELECT id, nombre FROM candidatos WHERE nombre_norm = '' OR nombre_norm IS NULL")
            pendientes = cur.fetchall()
            for r in pendientes:
                n = unicodedata.normalize("NFD", r["nombre"].lower().strip()).encode("ascii","ignore").decode("ascii")
                n = " ".join(n.split())
                cur.execute("UPDATE candidatos SET nombre_norm = %s WHERE id = %s", (n, r["id"]))
            if pendientes:
                conn.commit()
                print(f"[MIGS]  nombre_norm poblado en {len(pendientes)} registros.", flush=True)
    finally:
        conn.close()


def run():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # Tabla usuarios
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usuarios (
                    id           INT AUTO_INCREMENT PRIMARY KEY,
                    nombre       VARCHAR(100) NOT NULL,
                    email        VARCHAR(100) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    perfil       ENUM('coordinadora','psicologa') NOT NULL DEFAULT 'psicologa',
                    activo       TINYINT(1) NOT NULL DEFAULT 1,
                    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)

            # Tabla permisos
            cur.execute("""
                CREATE TABLE IF NOT EXISTS permisos (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    nombre      VARCHAR(50) NOT NULL UNIQUE,
                    descripcion VARCHAR(200)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)

            # Tabla relación usuario-permisos
            cur.execute("""
                CREATE TABLE IF NOT EXISTS usuario_permisos (
                    usuario_id INT NOT NULL,
                    permiso_id INT NOT NULL,
                    PRIMARY KEY (usuario_id, permiso_id),
                    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE,
                    FOREIGN KEY (permiso_id) REFERENCES permisos(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
            """)

            # Insertar permisos del sistema
            for nombre, descripcion in PERMISOS_DISPONIBLES.items():
                cur.execute(
                    "INSERT IGNORE INTO permisos (nombre, descripcion) VALUES (%s, %s)",
                    (nombre, descripcion),
                )

            # Crear usuario coordinadora inicial si no existe ninguno
            cur.execute("SELECT COUNT(*) AS n FROM usuarios")
            if cur.fetchone()["n"] == 0:
                hashed = hash_password("Admin123!")
                cur.execute(
                    "INSERT INTO usuarios (nombre, email, password_hash, perfil, activo) "
                    "VALUES (%s, %s, %s, %s, 1)",
                    ("Administrador", "admin@but.com", hashed, "coordinadora"),
                )
                admin_id = cur.lastrowid
                # Asignar todos los permisos al admin inicial
                cur.execute("SELECT id, nombre FROM permisos")
                for p in cur.fetchall():
                    cur.execute(
                        "INSERT IGNORE INTO usuario_permisos (usuario_id, permiso_id) VALUES (%s, %s)",
                        (admin_id, p["id"]),
                    )
                print("[AUTH]  Usuario inicial creado: admin@but.com / Admin123!", flush=True)

            # Tabla paquetes de búsqueda
            cur.execute("""
                CREATE TABLE IF NOT EXISTS paquetes_busqueda (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    nombre      VARCHAR(100) NOT NULL,
                    descripcion VARCHAR(200),
                    palabras    TEXT NOT NULL,
                    departamento VARCHAR(100),
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """)

        conn.commit()
    finally:
        conn.close()

    # Migración separada: columna nombre_norm en candidatos (fuera del bloque DDL principal)
    _migrar_nombre_norm()
