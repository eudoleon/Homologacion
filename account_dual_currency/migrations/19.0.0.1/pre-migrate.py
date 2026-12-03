# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def _convert_column_to_company_dependent_jsonb(cr, table_name, column_name):
    """Convierte una columna escalar (ej. double precision en V16) a jsonb
    con formato company_dependent de Odoo 19: {"<company_id>": valor}."""
    cr.execute(
        """
        SELECT data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = %s
          AND column_name = %s
        """,
        (table_name, column_name),
    )
    row = cr.fetchone()
    if not row or row[0] == "jsonb":
        return

    cr.execute("SELECT id FROM res_company ORDER BY id")
    company_ids = [r[0] for r in cr.fetchall()] or [1]
    pairs = ", ".join(f"'{cid}', \"{column_name}\"" for cid in company_ids)

    _logger.info(
        "account_dual_currency pre-migrate: convirtiendo %s.%s (%s -> jsonb) para compañías %s",
        table_name,
        column_name,
        row[0],
        company_ids,
    )
    cr.execute(
        f"""
        ALTER TABLE "{table_name}"
        ALTER COLUMN "{column_name}" DROP DEFAULT
        """
    )
    cr.execute(
        f"""
        ALTER TABLE "{table_name}"
        ALTER COLUMN "{column_name}" TYPE jsonb
        USING CASE
            WHEN "{column_name}" IS NULL THEN NULL
            ELSE jsonb_build_object({pairs})
        END
        """
    )


def migrate(cr, version):
    """Solo se ejecuta al actualizar account_dual_currency hacia 19.0.0.1."""
    if not version:
        return

    _convert_column_to_company_dependent_jsonb(cr, "product_product", "standard_price_usd")
