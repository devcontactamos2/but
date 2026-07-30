"""
Crea la base de datos `but`, la tabla `candidatos` y carga los datos simulados.
Ejecutar una sola vez: python db/setup.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pymysql
from mock_data import CANDIDATOS

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "charset": "utf8mb4",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS `candidatos` (
  `id`               INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  `nombre`           VARCHAR(255)      NOT NULL,
  `profesion`        VARCHAR(255)      NOT NULL,
  `ciudad`           VARCHAR(100)      NOT NULL,
  `experiencia_anios` TINYINT UNSIGNED NOT NULL DEFAULT 0,
  `fecha_subida`     DATE              NOT NULL,
  `archivo`          VARCHAR(255)      NOT NULL,
  `texto_completo`   LONGTEXT          NOT NULL,
  `drive_file_id`    VARCHAR(100)      DEFAULT NULL,
  `created_at`       TIMESTAMP         DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  FULLTEXT INDEX `ft_busqueda` (`nombre`, `profesion`, `texto_completo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

INSERT_SQL = """
INSERT INTO `candidatos`
  (nombre, profesion, ciudad, experiencia_anios, fecha_subida, archivo, texto_completo)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""


def main():
    conn = pymysql.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE DATABASE IF NOT EXISTS `but` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            cur.execute("USE `but`;")
            cur.execute(SCHEMA_SQL)
            print("Tabla `candidatos` creada.")

            cur.execute("SELECT COUNT(*) FROM `candidatos`;")
            existing = cur.fetchone()[0]
            if existing > 0:
                print(f"La tabla ya tiene {existing} registros. No se insertan duplicados.")
                conn.commit()
                return

            rows = [
                (
                    c["nombre"],
                    c["profesion"],
                    c["ciudad"],
                    c["experiencia_anios"],
                    c["fecha_subida"],
                    c["archivo"],
                    c["texto_completo"],
                )
                for c in CANDIDATOS
            ]
            cur.executemany(INSERT_SQL, rows)
            conn.commit()
            print(f"{cur.rowcount} candidatos insertados correctamente.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
