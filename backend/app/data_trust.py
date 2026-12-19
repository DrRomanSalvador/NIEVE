"""Evaluación declarada de disponibilidad y frescura de fuentes.

No evalúa exactitud de predicciones ni condiciones de nieve. Solo responde a:
¿qué fuente está disponible y cuánto tiempo lleva su último dato válido respecto
a una política de frescura declarada?

Umbrales: son política operativa configurable, no mediciones ni hechos.
Un umbral ausente produce SIN_POLITICA, nunca un valor inventado.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

# Política por defecto: max_age_seconds por fuente. Valores elegidos como orden
# de magnitud de la frecuencia esperada de cada proveedor; deben revisarse con
# el operador antes de usarse como compromiso de servicio.
DEFAULT_POLICY_SECONDS: dict[str, int] = {
    "weather_formigal": 3 * 3600,
    "weather_formigal_full": 3 * 3600,
    "aramon_snow_report": 26 * 3600,
    "saih_telenivometers": 6 * 3600,
    "aemet_mountain_bulletin": 26 * 3600,
    "ecmwf_open_data": 26 * 3600,
    "clms_fsc_catalogue": 8 * 24 * 3600,
    "che_erhin_weekly": 8 * 24 * 3600,
    "icearagon_services": 8 * 24 * 3600,
}

VERDICTS = ("FRESCO", "VENCIDO", "SIN_DATOS", "DESACTIVADO", "SIN_POLITICA", "SIN_EDAD")


def policy_from_env() -> dict[str, int]:
    """Permite sobrescribir un umbral concreto: TRUST_MAX_AGE_<FUENTE>_SECONDS."""
    policy = dict(DEFAULT_POLICY_SECONDS)
    for key in list(policy):
        override = os.getenv(f"TRUST_MAX_AGE_{key.upper()}_SECONDS", "").strip()
        if override.isdigit():
            policy[key] = int(override)
    return policy


def classify_source(
    name: str, entry: dict[str, Any] | None, policy: dict[str, int]
) -> dict[str, Any]:
    entry = entry or {}
    source_class = entry.get("class") or "MISSING"
    age = entry.get("age_seconds")
    max_age = policy.get(name)

    if source_class == "DISABLED":
        verdict, reason = "DESACTIVADO", "fuente desactivada o sin configurar"
    elif source_class == "MISSING" and entry.get("last_success_at") is None:
        verdict, reason = "SIN_DATOS", "sin registro de último éxito"
    elif max_age is None:
        verdict, reason = "SIN_POLITICA", "sin umbral de frescura declarado"
    elif not isinstance(age, (int, float)):
        verdict, reason = "SIN_EDAD", "la fuente no informa antigüedad"
    elif age <= max_age:
        verdict, reason = "FRESCO", "antigüedad dentro de la política"
    else:
        verdict, reason = "VENCIDO", "antigüedad superior a la política"

    return {
        "verdict": verdict,
        "reason": reason,
        "class": source_class,
        "status": entry.get("status"),
        "age_seconds": age,
        "max_age_seconds": max_age,
        "last_success_at": entry.get("last_success_at"),
        "has_payload": entry.get("has_payload"),
    }


def evaluate(
    situation: dict[str, Any], policy: dict[str, int] | None = None
) -> dict[str, Any]:
    policy = policy if policy is not None else DEFAULT_POLICY_SECONDS
    sources_in = situation.get("sources") or {}
    sources = {
        name: classify_source(name, entry, policy)
        for name, entry in sorted(sources_in.items())
    }
    counts: dict[str, int] = {verdict: 0 for verdict in VERDICTS}
    for item in sources.values():
        counts[item["verdict"]] += 1
    breaches = [
        {
            "source": name,
            "verdict": item["verdict"],
            "age_seconds": item["age_seconds"],
            "max_age_seconds": item["max_age_seconds"],
        }
        for name, item in sources.items()
        if item["verdict"] in {"VENCIDO", "SIN_DATOS"}
    ]

    usable = counts["FRESCO"]
    if not sources:
        availability = "SIN_FUENTES"
    elif usable == 0:
        availability = "SIN_DATOS_UTILIZABLES"
    elif breaches:
        availability = "DISPONIBILIDAD_PARCIAL"
    else:
        availability = "DISPONIBILIDAD_COMPLETA"

    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "situation_at": situation.get("situation_at"),
        "availability": availability,
        "counts": counts,
        "sources": sources,
        "breaches": breaches,
        "policy": {
            "origin": "declared_defaults",
            "unit": "seconds",
            "note": "Umbrales de política operativa; no son mediciones ni SLA acordado.",
        },
        "limits": {
            "evaluates": "disponibilidad y frescura de fuentes",
            "does_not_evaluate": [
                "exactitud de la predicción",
                "condiciones de nieve o de pista",
                "apertura, cierre o seguridad",
                "validez científica del modelo",
            ],
        },
    }


CSV_COLUMNS = (
    "fuente",
    "veredicto",
    "motivo",
    "estado_proveedor",
    "antiguedad_segundos",
    "antiguedad_legible",
    "umbral_segundos",
    "ultimo_exito",
    "payload_presente",
    "evaluado_en",
    "disponibilidad",
)


def _csv_value(value: Any) -> str:
    if value is None or value == "":
        return "AUSENTE"
    if isinstance(value, bool):
        return "si" if value else "no"
    return str(value)


def human_age(seconds: Any) -> str:
    if not isinstance(seconds, (int, float)):
        return "AUSENTE"
    total = max(0, int(round(seconds)))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days} d {hours} h"
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min"


def to_csv(payload: dict[str, Any]) -> str:
    """Informe CSV de una evaluación. Nunca rellena ausencias con ceros."""
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    evaluated = payload.get("evaluated_at")
    availability = payload.get("availability")
    for name, item in sorted((payload.get("sources") or {}).items()):
        writer.writerow(
            {
                "fuente": name,
                "veredicto": _csv_value(item.get("verdict")),
                "motivo": _csv_value(item.get("reason")),
                "estado_proveedor": _csv_value(item.get("class")),
                "antiguedad_segundos": _csv_value(item.get("age_seconds")),
                "antiguedad_legible": human_age(item.get("age_seconds")),
                "umbral_segundos": _csv_value(item.get("max_age_seconds")),
                "ultimo_exito": _csv_value(item.get("last_success_at")),
                "payload_presente": _csv_value(item.get("has_payload")),
                "evaluado_en": _csv_value(evaluated),
                "disponibilidad": _csv_value(availability),
            }
        )
    return buffer.getvalue()


def build_data_trust() -> dict[str, Any]:
    from .realtime_situation import build_realtime_situation

    return evaluate(build_realtime_situation(), policy_from_env())
