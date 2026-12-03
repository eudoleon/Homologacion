# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def _sanitize_municipality_fk(cr, table_name, column_name="municipality_id"):
    """Limpia FKs heredadas (ej. hacia res_city en V16) e IDs huérfanos antes de
    que Odoo 19 cree la FK hacia res_country_state_municipality."""
    cr.execute("SELECT to_regclass(%s)", (f"public.{table_name}",))
    if not cr.fetchone()[0]:
        return

    cr.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = %s
          AND column_name = %s
        """,
        (table_name, column_name),
    )
    if not cr.fetchone():
        return

    # Eliminar FKs heredadas que apunten a otra tabla distinta de res_country_state_municipality
    cr.execute(
        """
        SELECT tc.constraint_name, ccu.table_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
        JOIN information_schema.constraint_column_usage ccu
          ON tc.constraint_name = ccu.constraint_name
         AND tc.table_schema = ccu.table_schema
        WHERE tc.constraint_type = 'FOREIGN KEY'
          AND tc.table_schema = 'public'
          AND tc.table_name = %s
          AND kcu.column_name = %s
        """,
        (table_name, column_name),
    )
    for constraint_name, ref_table in cr.fetchall():
        if ref_table != "res_country_state_municipality":
            _logger.info(
                "l10n_ve_full pre-migrate: eliminando FK heredada %s.%s -> %s (%s)",
                table_name,
                column_name,
                ref_table,
                constraint_name,
            )
            cr.execute(
                f'ALTER TABLE "{table_name}" DROP CONSTRAINT IF EXISTS "{constraint_name}"'
            )

    cr.execute("SELECT to_regclass('public.res_country_state_municipality')")
    municipality_table_exists = bool(cr.fetchone()[0])

    if not municipality_table_exists:
        cr.execute(
            f'UPDATE "{table_name}" SET "{column_name}" = NULL WHERE "{column_name}" IS NOT NULL'
        )
        if cr.rowcount:
            _logger.info(
                "l10n_ve_full pre-migrate: limpiados %s registros en %s.%s (res_country_state_municipality aún no existe)",
                cr.rowcount,
                table_name,
                column_name,
            )
    else:
        cr.execute(
            f"""
            UPDATE "{table_name}" t
            SET "{column_name}" = NULL
            WHERE t."{column_name}" IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM res_country_state_municipality m
                  WHERE m.id = t."{column_name}"
              )
            """
        )
        if cr.rowcount:
            _logger.info(
                "l10n_ve_full pre-migrate: limpiados %s registros huérfanos en %s.%s",
                cr.rowcount,
                table_name,
                column_name,
            )


def migrate(cr, version):
    """Solo se ejecuta al actualizar l10n_ve_full desde una versión anterior a 19.0.1.0.0."""
    if not version:
        return

    _logger.info(
        "l10n_ve_full pre-migrate (%s -> 19.0.1.0.0): saneando municipality_id",
        version,
    )
    _sanitize_municipality_fk(cr, "res_country_state_municipality_parish", "municipality_id")
    _sanitize_municipality_fk(cr, "res_partner", "municipality_id")
