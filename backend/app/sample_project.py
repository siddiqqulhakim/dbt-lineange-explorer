"""A small, self-contained dbt project used by the "Load Demo Project" button.

It is a synthetic e-commerce pipeline: 4 raw sources, 4 staging models, 1
intermediate model and 2 marts - complete with compiled SQL, schema.yml
descriptions, generic tests and a catalog so every UI feature has data to show.
"""

from __future__ import annotations

from typing import Any

SOURCE_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "raw.orders": [
        ("order_id", "Nomor pesanan unik dari sistem kasir"),
        ("customer_id", "ID pelanggan yang membuat pesanan"),
        ("product_id", "ID produk yang dibeli"),
        ("order_date", "Tanggal pesanan dibuat"),
        ("status", "Status pesanan saat dibuat"),
        ("amount", "Nilai total pesanan dalam Rupiah"),
    ],
    "raw.customers": [
        ("customer_id", "ID pelanggan unik"),
        ("customer_name", "Nama lengkap pelanggan"),
        ("email", "Alamat email pelanggan"),
        ("city", "Kota tempat pelanggan tinggal"),
        ("signup_date", "Tanggal pelanggan mendaftar"),
        ("segment", "Segmen pelanggan: retail atau corporate"),
    ],
    "raw.products": [
        ("product_id", "ID produk unik"),
        ("product_name", "Nama produk"),
        ("category", "Kategori produk"),
        ("unit_price", "Harga satuan produk"),
    ],
    "raw.payments": [
        ("payment_id", "ID transaksi pembayaran"),
        ("order_id", "ID pesanan yang dibayar"),
        ("paid_amount", "Jumlah yang sudah dibayar"),
        ("payment_method", "Metode pembayaran yang digunakan"),
        ("paid_at", "Waktu pembayaran diterima"),
    ],
}

STG_SQL: dict[str, str] = {
    "stg_orders": """select
    order_id,
    customer_id,
    product_id,
    cast(order_date as timestamp) as order_date,
    status as order_status,
    cast(amount as decimal(18, 2)) as order_amount
from "RAW"."RAW"."RAW_ORDERS"
""",
    "stg_customers": """select
    customer_id,
    customer_name,
    lower(email) as email,
    city,
    cast(signup_date as date) as signup_date,
    segment as customer_segment
from "RAW"."RAW"."RAW_CUSTOMERS"
""",
    "stg_products": """select
    product_id,
    product_name,
    category,
    cast(unit_price as decimal(18, 2)) as unit_price
from "RAW"."RAW"."RAW_PRODUCTS"
""",
    "stg_payments": """select
    payment_id,
    order_id,
    cast(paid_amount as decimal(18, 2)) as paid_amount,
    payment_method,
    cast(paid_at as timestamp) as paid_at
from "RAW"."RAW"."RAW_PAYMENTS"
""",
}

MODEL_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "stg_orders": [
        ("order_id", "Nomor pesanan unik"),
        ("customer_id", "ID pelanggan"),
        ("product_id", "ID produk"),
        ("order_date", "Tanggal pesanan dibuat"),
        ("order_status", "Status pesanan"),
        ("order_amount", "Nilai total pesanan"),
    ],
    "stg_customers": [
        ("customer_id", "ID pelanggan unik"),
        ("customer_name", "Nama lengkap pelanggan"),
        ("email", "Alamat email lowercase"),
        ("city", "Kota pelanggan"),
        ("signup_date", "Tanggal pendaftaran"),
        ("customer_segment", "Segmen pelanggan"),
    ],
    "stg_products": [
        ("product_id", "ID produk"),
        ("product_name", "Nama produk"),
        ("category", "Kategori produk"),
        ("unit_price", "Harga satuan"),
    ],
    "stg_payments": [
        ("payment_id", "ID pembayaran"),
        ("order_id", "ID pesanan"),
        ("paid_amount", "Jumlah dibayar"),
        ("payment_method", "Metode pembayaran"),
        ("paid_at", "Waktu pembayaran"),
    ],
    "int_orders_enriched": [
        ("order_id", "Nomor pesanan unik"),
        ("customer_id", "ID pelanggan"),
        ("product_id", "ID produk"),
        ("order_date", "Tanggal pesanan"),
        ("order_status", "Status pesanan"),
        ("order_amount", "Nilai total pesanan"),
        ("customer_name", "Nama pelanggan"),
        ("customer_segment", "Segmen pelanggan"),
        ("city", "Kota pelanggan"),
        ("product_name", "Nama produk"),
        ("category", "Kategori produk"),
        ("unit_price", "Harga satuan produk"),
    ],
    "fct_orders": [
        ("order_id", "Nomor pesanan unik"),
        ("customer_id", "ID pelanggan"),
        ("product_id", "ID produk"),
        ("order_date", "Tanggal pesanan"),
        ("order_status", "Status pesanan"),
        ("order_amount", "Nilai total pesanan"),
        ("customer_name", "Nama pelanggan"),
        ("customer_segment", "Segmen pelanggan"),
        ("product_name", "Nama produk"),
        ("category", "Kategori produk"),
        ("paid_amount", "Jumlah yang dibayar"),
        ("payment_method", "Metode pembayaran"),
        ("payment_status", "Status pembayaran: paid atau unpaid"),
    ],
    "fct_customer_summary": [
        ("customer_id", "ID pelanggan unik"),
        ("customer_name", "Nama pelanggan"),
        ("customer_segment", "Segmen pelanggan"),
        ("city", "Kota pelanggan"),
        ("order_count", "Jumlah pesanan pelanggan"),
        ("total_order_amount", "Total nilai pesanan"),
        ("total_paid_amount", "Total pembayaran diterima"),
    ],
}

INT_SQL = """select
    o.order_id,
    o.customer_id,
    o.product_id,
    o.order_date,
    o.order_status,
    o.order_amount,
    c.customer_name,
    c.customer_segment,
    c.city,
    p.product_name,
    p.category,
    p.unit_price
from "DEMO_DB"."STAGING"."STG_ORDERS" as o
left join "DEMO_DB"."STAGING"."STG_CUSTOMERS" as c on o.customer_id = c.customer_id
left join "DEMO_DB"."STAGING"."STG_PRODUCTS" as p on o.product_id = p.product_id
"""

FCT_ORDERS_SQL = """select
    e.order_id,
    e.customer_id,
    e.product_id,
    e.order_date,
    e.order_status,
    e.order_amount,
    e.customer_name,
    e.customer_segment,
    e.product_name,
    e.category,
    cast(coalesce(pay.paid_amount, 0) as decimal(18, 2)) as paid_amount,
    pay.payment_method,
    case when pay.paid_amount is null then 'unpaid' else 'paid' end as payment_status
from "DEMO_DB"."INTERMEDIATE"."INT_ORDERS_ENRICHED" as e
left join "DEMO_DB"."STAGING"."STG_PAYMENTS" as pay on e.order_id = pay.order_id
"""

FCT_SUMMARY_SQL = """select
    customer_id,
    customer_name,
    customer_segment,
    city,
    count(*) as order_count,
    sum(order_amount) as total_order_amount,
    sum(paid_amount) as total_paid_amount
from "DEMO_DB"."ANALYTICS"."FCT_ORDERS"
group by customer_id, customer_name, customer_segment, city
"""

MODEL_SQL: dict[str, str] = {**STG_SQL, "int_orders_enriched": INT_SQL, "fct_orders": FCT_ORDERS_SQL, "fct_customer_summary": FCT_SUMMARY_SQL}

MODEL_META: dict[str, dict[str, Any]] = {
    "stg_orders": {
        "schema": "STAGING",
        "materialized": "view",
        "description": "Model staging untuk tabel pesanan mentah.",
        "parents": ["source.demo.raw.orders"],
    },
    "stg_customers": {
        "schema": "STAGING",
        "materialized": "view",
        "description": "Model staging untuk data pelanggan mentah.",
        "parents": ["source.demo.raw.customers"],
    },
    "stg_products": {
        "schema": "STAGING",
        "materialized": "view",
        "description": "Model staging untuk katalog produk.",
        "parents": ["source.demo.raw.products"],
    },
    "stg_payments": {
        "schema": "STAGING",
        "materialized": "view",
        "description": "Model staging untuk transaksi pembayaran.",
        "parents": ["source.demo.raw.payments"],
    },
    "int_orders_enriched": {
        "schema": "INTERMEDIATE",
        "materialized": "view",
        "description": "Pesanan yang sudah diperkaya dengan data pelanggan dan produk.",
        "parents": [
            "model.demo.stg_orders",
            "model.demo.stg_customers",
            "model.demo.stg_products",
        ],
    },
    "fct_orders": {
        "schema": "ANALYTICS",
        "materialized": "table",
        "description": "Fakta pesanan satu baris per pesanan, lengkap dengan status pembayaran.",
        "parents": ["model.demo.int_orders_enriched", "model.demo.stg_payments"],
    },
    "fct_customer_summary": {
        "schema": "ANALYTICS",
        "materialized": "table",
        "description": "Ringkasan nilai pesanan per pelanggan.",
        "parents": ["model.demo.fct_orders"],
    },
}

CATALOG_TYPES: dict[str, dict[str, str]] = {
    "stg_orders": {"order_id": "NUMBER", "customer_id": "NUMBER", "product_id": "NUMBER", "order_date": "TIMESTAMP_NTZ", "order_status": "TEXT", "order_amount": "DECIMAL(18,2)"},
    "stg_customers": {"customer_id": "NUMBER", "customer_name": "TEXT", "email": "TEXT", "city": "TEXT", "signup_date": "DATE", "customer_segment": "TEXT"},
    "stg_products": {"product_id": "NUMBER", "product_name": "TEXT", "category": "TEXT", "unit_price": "DECIMAL(18,2)"},
    "stg_payments": {"payment_id": "NUMBER", "order_id": "NUMBER", "paid_amount": "DECIMAL(18,2)", "payment_method": "TEXT", "paid_at": "TIMESTAMP_NTZ"},
    "int_orders_enriched": {"order_id": "NUMBER", "customer_id": "NUMBER", "product_id": "NUMBER", "order_date": "TIMESTAMP_NTZ", "order_status": "TEXT", "order_amount": "DECIMAL(18,2)", "customer_name": "TEXT", "customer_segment": "TEXT", "city": "TEXT", "product_name": "TEXT", "category": "TEXT", "unit_price": "DECIMAL(18,2)"},
    "fct_orders": {"order_id": "NUMBER", "customer_id": "NUMBER", "product_id": "NUMBER", "order_date": "TIMESTAMP_NTZ", "order_status": "TEXT", "order_amount": "DECIMAL(18,2)", "customer_name": "TEXT", "customer_segment": "TEXT", "product_name": "TEXT", "category": "TEXT", "paid_amount": "DECIMAL(18,2)", "payment_method": "TEXT", "payment_status": "TEXT"},
    "fct_customer_summary": {"customer_id": "NUMBER", "customer_name": "TEXT", "customer_segment": "TEXT", "city": "TEXT", "order_count": "NUMBER", "total_order_amount": "DECIMAL(38,2)", "total_paid_amount": "DECIMAL(38,2)"},
}

# (model, column, test name)
TESTS: list[tuple[str, str, str]] = [
    ("stg_orders", "order_id", "not_null"),
    ("stg_orders", "order_id", "unique"),
    ("stg_orders", "customer_id", "not_null"),
    ("stg_customers", "customer_id", "not_null"),
    ("stg_customers", "customer_id", "unique"),
    ("stg_customers", "email", "not_null"),
    ("stg_products", "product_id", "not_null"),
    ("stg_products", "product_id", "unique"),
    ("stg_payments", "payment_id", "not_null"),
    ("stg_payments", "order_id", "not_null"),
    ("int_orders_enriched", "order_id", "not_null"),
    ("int_orders_enriched", "order_id", "unique"),
    ("int_orders_enriched", "customer_id", "not_null"),
    ("fct_orders", "order_id", "not_null"),
    ("fct_orders", "order_id", "unique"),
    ("fct_orders", "customer_id", "not_null"),
    ("fct_orders", "payment_status", "not_null"),
    ("fct_customer_summary", "customer_id", "not_null"),
    ("fct_customer_summary", "customer_id", "unique"),
]


def _columns_meta(columns: list[tuple[str, str]]) -> dict[str, dict[str, Any]]:
    return {
        name: {
            "name": name,
            "description": description,
            "meta": {},
            "data_type": None,
            "constraints": [],
            "quote": None,
            "config": {"meta": {}, "tags": []},
            "tags": [],
            "granularity": None,
        }
        for name, description in columns
    }


def build_sample_project() -> dict[str, Any]:
    manifest_nodes: dict[str, Any] = {}
    manifest_sources: dict[str, Any] = {}
    catalog_nodes: dict[str, Any] = {}
    results: list[dict[str, Any]] = []

    for source_name, columns in SOURCE_COLUMNS.items():
        unique_id = f"source.demo.raw.{source_name.split('.')[1]}"
        identifier = "RAW_" + source_name.split(".")[1].upper()
        manifest_sources[unique_id] = {
            "database": "RAW",
            "schema": "RAW",
            "name": source_name.split(".")[1],
            "identifier": identifier,
            "resource_type": "source",
            "package_name": "demo",
            "path": "models/sources.yml",
            "original_file_path": "models/sources.yml",
            "unique_id": unique_id,
            "fqn": ["demo", "raw", source_name.split(".")[1]],
            "source_name": "raw",
            "source_description": "Data mentah yang masuk dari sistem operasional.",
            "loader": "SNOWFLAKE_CSV",
            "quoting": {"database": None, "schema": None, "identifier": None, "column": None},
            "description": f"Sumber mentah tabel {identifier}.",
            "columns": _columns_meta(columns),
            "tags": [],
            "config": {"enabled": True},
        }
        catalog_nodes[unique_id] = {
            "metadata": {
                "type": "BASE TABLE",
                "schema": "RAW",
                "name": identifier,
                "database": "RAW",
                "comment": f"Tabel mentah {identifier}.",
                "owner": "DATA_PLATFORM",
            },
            "columns": {
                name.upper(): {"type": "TEXT", "name": name.upper(), "index": index + 1, "comment": description}
                for index, (name, description) in enumerate(columns)
            },
            "stats": {},
        }

    for model_name, meta in MODEL_META.items():
        unique_id = f"model.demo.{model_name}"
        manifest_nodes[unique_id] = {
            "database": "DEMO_DB",
            "schema": meta["schema"],
            "name": model_name,
            "resource_type": "model",
            "package_name": "demo",
            "path": f"{meta['schema'].lower()}/{model_name}.sql",
            "original_file_path": f"models/{meta['schema'].lower()}/{model_name}.sql",
            "unique_id": unique_id,
            "fqn": ["demo", meta["schema"].lower(), model_name],
            "alias": model_name,
            "checksum": {"name": "sha256", "checksum": "0" * 64},
            "config": {
                "enabled": True,
                "alias": model_name,
                "schema": meta["schema"],
                "database": "DEMO_DB",
                "materialized": meta["materialized"],
                "tags": ["demo"],
            },
            "tags": ["demo"],
            "description": meta["description"],
            "columns": _columns_meta(MODEL_COLUMNS[model_name]),
            "meta": {},
            "group": None,
            "patch_path": f"demo://models/{meta['schema'].lower()}/{model_name}.sql",
            "depends_on": {"macros": ["macro.dbt.current_timestamp"], "nodes": meta["parents"]},
            "compiled_path": f"target/compiled/demo/{meta['schema'].lower()}/{model_name}.sql",
            "compiled_code": MODEL_SQL[model_name],
            "raw_code": MODEL_SQL[model_name],
            "language": "sql",
        }
        catalog_nodes[unique_id] = {
            "metadata": {
                "type": "BASE TABLE" if meta["materialized"] == "table" else "VIEW",
                "schema": meta["schema"],
                "name": model_name.upper(),
                "database": "DEMO_DB",
                "comment": meta["description"],
                "owner": "DATA_PLATFORM",
            },
            "columns": {
                name.upper(): {"type": data_type, "name": name.upper(), "index": index + 1, "comment": ""}
                for index, (name, data_type) in enumerate(CATALOG_TYPES[model_name].items())
            },
            "stats": {},
        }

    for index, (model_name, column_name, test_name) in enumerate(TESTS):
        unique_id = f"test.demo.{test_name}_{model_name}_{column_name}.{index:04d}"
        manifest_nodes[unique_id] = {
            "database": "DEMO_DB",
            "schema": f"dbt_test__audit",
            "name": f"{test_name}_{model_name}_{column_name}",
            "resource_type": "test",
            "package_name": "demo",
            "path": f"{model_name}.yml",
            "original_file_path": f"models/{MODEL_META[model_name]['schema'].lower()}/{model_name}.yml",
            "unique_id": unique_id,
            "fqn": ["demo", test_name, model_name, column_name],
            "alias": f"{test_name}_{model_name}_{column_name}",
            "config": {"enabled": True, "severity": "ERROR", "materialized": "test"},
            "tags": [],
            "description": "",
            "columns": {},
            "meta": {},
            "group": None,
            "depends_on": {"macros": ["macro.dbt.test_not_null"], "nodes": [f"model.demo.{model_name}"]},
            "attached_node": f"model.demo.{model_name}",
            "column_name": column_name,
            "test_metadata": {"name": test_name, "kwargs": {"column_name": column_name}},
            "file_key_name": f"{model_name}.yml",
            "compiled_code": None,
            "raw_code": "",
            "language": "sql",
        }
        results.append({"unique_id": unique_id, "status": "pass", "failures": 0, "execution_time": 0.1})

    manifest = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
            "dbt_version": "1.9.11",
            "project_name": "demo",
            "adapter_type": "snowflake",
            "generated_at": "2026-01-01T00:00:00.000000Z",
        },
        "nodes": manifest_nodes,
        "sources": manifest_sources,
        "macros": {},
        "parent_map": {},
        "child_map": {},
    }

    catalog = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/catalog/v1.json",
            "dbt_version": "1.9.11",
            "generated_at": "2026-01-01T00:00:00.000000Z",
        },
        "nodes": catalog_nodes,
        "sources": {},
    }

    run_results = {
        "metadata": {"dbt_schema_version": "https://schemas.getdbt.com/dbt/run-results/v6.json", "dbt_version": "1.9.11"},
        "results": results,
        "elapsed_time": 1.23,
        "args": {},
    }

    project_yml = {
        "name": "demo",
        "version": "1.0.0",
        "config-version": 2,
        "profile": "demo",
        "model-paths": ["models"],
        "seed-paths": ["seeds"],
        "models": {
            "demo": {
                "staging": {"+materialized": "view"},
                "intermediate": {"+materialized": "view"},
                "analytics": {"+materialized": "table"},
            }
        },
    }

    return {
        "manifest": manifest,
        "catalog": catalog,
        "run_results": run_results,
        "project_yml": project_yml,
    }
