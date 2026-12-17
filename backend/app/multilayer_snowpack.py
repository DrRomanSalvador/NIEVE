"""Layer-resolved snowpack screening model.

This module is deliberately isolated from the production predictor until its
interfaces, tests, and observational forcing adapters are reviewed. It provides
an explicit layer state and conservative water-mass accounting. Adjacent-layer
conductive exchange and rain sensible enthalpy are represented; energy fluxes
remain a documented bulk closure, not a full SNOWPACK/Crocus solver.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from math import isfinite
from typing import Any, Mapping, Sequence

MODEL_VERSION = "0.2.0-multilayer"
RHO_ICE_KG_M3 = 917.0
LATENT_HEAT_FUSION_MJ_KG = 0.334
LATENT_HEAT_SUBLIMATION_MJ_KG = 2.834
CP_ICE_MJ_KG_K = 0.0021
CP_WATER_MJ_KG_K = 0.004186
RHO_AIR_KG_M3 = 1.225
CP_AIR_J_KG_K = 1005.0
STEFAN_BOLTZMANN = 5.670374419e-8
MASS_TOL_MM = 1e-8


def _number(value: Any, name: str, *, minimum: float | None = None,
            maximum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} must be <= {maximum}")
    return result


@dataclass(frozen=True)
class SnowPhysicsParameters:
    """Versioned, explicit prior parameters; ranges are plausibility guards, not calibration."""

    version: str = "snow-physics-priors-2026.2"
    phase_transition_center_c: float = 1.0
    phase_transition_slope_per_c: float = 1.55
    fresh_snow_density_kg_m3: float = 100.0
    liquid_retention_fraction: float = 0.05
    compaction_rate_per_hour: float = 1.0e-5
    compaction_overburden_scale_mm: float = 100.0
    compaction_temperature_scale_c: float = 8.0
    grain_growth_base_mm_per_hour: float = 0.0004
    grain_growth_temperature_coefficient: float = 0.00015
    albedo_decay_base_per_hour: float = 0.00018
    albedo_grain_coefficient: float = 0.00004
    sensible_exchange_coefficient: float = 0.0015
    snow_thermal_conductivity_w_m_k: float = 0.25

    def validate(self) -> None:
        if not self.version or not isinstance(self.version, str):
            raise ValueError("physics parameter version must be a non-empty string")
        ranges = {
            "phase_transition_center_c": (-5.0, 5.0),
            "phase_transition_slope_per_c": (0.1, 10.0),
            "fresh_snow_density_kg_m3": (50.0, 250.0),
            "liquid_retention_fraction": (0.0, 0.2),
            "compaction_rate_per_hour": (0.0, 0.01),
            "compaction_overburden_scale_mm": (1.0, 1000.0),
            "compaction_temperature_scale_c": (1.0, 30.0),
            "grain_growth_base_mm_per_hour": (0.0, 0.1),
            "grain_growth_temperature_coefficient": (0.0, 0.01),
            "albedo_decay_base_per_hour": (0.0, 0.01),
            "albedo_grain_coefficient": (0.0, 0.01),
            "sensible_exchange_coefficient": (0.0, 0.1),
            "snow_thermal_conductivity_w_m_k": (0.02, 2.0),
        }
        for name, (lower, upper) in ranges.items():
            _number(getattr(self, name), name, minimum=lower, maximum=upper)


@dataclass
class SnowLayer:
    """One homogeneous model layer; SWE values are kg m-2 (numerically mm)."""

    ice_swe_mm: float
    liquid_swe_mm: float = 0.0
    density_kg_m3: float = 180.0
    temperature_c: float = -2.0
    grain_radius_mm: float = 0.2
    albedo: float = 0.85
    age_hours: float = 0.0

    def validate(self) -> None:
        for name in ("ice_swe_mm", "liquid_swe_mm", "density_kg_m3",
                     "grain_radius_mm", "age_hours"):
            _number(getattr(self, name), name, minimum=0.0)
        _number(self.temperature_c, "temperature_c", minimum=-80.0, maximum=5.0)
        _number(self.albedo, "albedo", minimum=0.0, maximum=1.0)
        if self.ice_swe_mm > 0 and not 50.0 <= self.density_kg_m3 <= 917.0:
            raise ValueError("snow-layer density must be between 50 and 917 kg m-3")
        if self.ice_swe_mm == 0 and self.liquid_swe_mm == 0:
            raise ValueError("empty layers are not valid states")

    @property
    def depth_m(self) -> float:
        return self.ice_swe_mm / self.density_kg_m3 if self.ice_swe_mm else 0.0

    @property
    def cold_content_mj_m2(self) -> float:
        return self.ice_swe_mm * CP_ICE_MJ_KG_K * max(0.0, -self.temperature_c)


@dataclass
class SnowpackState:
    """Layers ordered bottom-to-top; last layer is the surface."""

    layers: list[SnowLayer] = field(default_factory=list)
    cumulative_runoff_mm: float = 0.0
    cumulative_sublimation_mm: float = 0.0
    cumulative_precipitation_mm: float = 0.0
    cumulative_melt_mm: float = 0.0
    cumulative_refreezing_mm: float = 0.0

    @property
    def ice_swe_mm(self) -> float:
        return sum(layer.ice_swe_mm for layer in self.layers)

    @property
    def liquid_swe_mm(self) -> float:
        return sum(layer.liquid_swe_mm for layer in self.layers)

    @property
    def total_swe_mm(self) -> float:
        return self.ice_swe_mm + self.liquid_swe_mm

    @property
    def depth_m(self) -> float:
        return sum(layer.depth_m for layer in self.layers)

    @property
    def cold_content_mj_m2(self) -> float:
        return sum(layer.cold_content_mj_m2 for layer in self.layers)

    def validate(self) -> None:
        for layer in self.layers:
            layer.validate()
        for name in ("cumulative_runoff_mm", "cumulative_sublimation_mm",
                     "cumulative_precipitation_mm", "cumulative_melt_mm",
                     "cumulative_refreezing_mm"):
            _number(getattr(self, name), name, minimum=0.0)


@dataclass(frozen=True)
class StepDiagnostics:
    mass_before_mm: float
    snowfall_mm: float
    rainfall_mm: float
    sublimation_mm: float
    runoff_mm: float
    mass_after_mm: float
    mass_balance_residual_mm: float
    net_energy_mj_m2: float
    cold_content_before_mj_m2: float
    cold_content_after_mj_m2: float
    melt_mm: float
    refreezing_mm: float
    energy_unresolved_mj_m2: float
    rain_advective_heat_mj_m2: float = 0.0


class MultilayerSnowpackModel:
    """A transparent, hourly, multilayer mass/energy-balance model.

    Forcing keys:
      required: air_temperature_c, shortwave_wm2
      optional: snowfall_mm, rainfall_mm, precipitation_mm, wind_speed_ms,
                relative_humidity_pct, rain_temperature_c, longwave_net_wm2,
                sensible_heat_wm2, latent_heat_wm2, ground_heat_wm2,
                timestep_hours.

    Positive energy flux is directed into the snowpack. Explicit turbulent
    fluxes override bulk estimates. Negative latent heat flux is paired with
    sublimation mass loss; positive vapour-deposition flux is rejected until
    its corresponding mass source is implemented. If precipitation_mm is
    supplied without phase components, a smooth temperature partition is
    used; it is a prior, not an observed phase measurement.
    """

    def __init__(self, state: SnowpackState | None = None, *,
                 parameters: SnowPhysicsParameters | None = None,
                 fresh_snow_density_kg_m3: float | None = None,
                 liquid_retention_fraction: float | None = None,
                 maximum_layers: int = 12):
        self.state = state or SnowpackState()
        if parameters is not None and (
            fresh_snow_density_kg_m3 is not None or
            liquid_retention_fraction is not None
        ):
            raise ValueError("use either parameters or individual parameter overrides")
        self.parameters = parameters or SnowPhysicsParameters(
            fresh_snow_density_kg_m3=(
                100.0 if fresh_snow_density_kg_m3 is None else fresh_snow_density_kg_m3
            ),
            liquid_retention_fraction=(
                0.05 if liquid_retention_fraction is None else liquid_retention_fraction
            ),
        )
        self.parameters.validate()
        if not isinstance(maximum_layers, int) or maximum_layers < 2:
            raise ValueError("maximum_layers must be an integer >= 2")
        self.maximum_layers = maximum_layers
        self.state.validate()

    def _phase_partition(self, forcing: Mapping[str, Any], air_temp: float) -> tuple[float, float]:
        if "snowfall_mm" in forcing or "rainfall_mm" in forcing:
            snow = _number(forcing.get("snowfall_mm", 0.0), "snowfall_mm", minimum=0.0)
            rain = _number(forcing.get("rainfall_mm", 0.0), "rainfall_mm", minimum=0.0)
            if "precipitation_mm" in forcing:
                total = _number(forcing["precipitation_mm"], "precipitation_mm", minimum=0.0)
                if abs((snow + rain) - total) > MASS_TOL_MM:
                    raise ValueError("snowfall_mm + rainfall_mm must equal precipitation_mm")
            return snow, rain
        total = _number(forcing.get("precipitation_mm", 0.0),
                        "precipitation_mm", minimum=0.0)
        snow_fraction = 1.0 / (1.0 + math.exp(
            max(-30.0, min(30.0, (air_temp - self.parameters.phase_transition_center_c) * self.parameters.phase_transition_slope_per_c))
        ))
        snow = total * snow_fraction
        return snow, total - snow

    def _energy_flux_mj_m2(self, forcing: Mapping[str, Any], surface: SnowLayer,
                           air_temp: float, dt_h: float) -> tuple[float, float]:
        sw = _number(forcing.get("shortwave_wm2", 0.0), "shortwave_wm2", minimum=0.0)
        net_sw = sw * (1.0 - surface.albedo)
        longwave = _number(forcing.get("longwave_net_wm2", 0.0),
                           "longwave_net_wm2")
        if "sensible_heat_wm2" in forcing:
            sensible = _number(forcing["sensible_heat_wm2"], "sensible_heat_wm2")
        else:
            wind = _number(forcing.get("wind_speed_ms", 0.0),
                           "wind_speed_ms", minimum=0.0, maximum=60.0)
            sensible = RHO_AIR_KG_M3 * CP_AIR_J_KG_K * self.parameters.sensible_exchange_coefficient * wind * (
                air_temp - surface.temperature_c
            )
        if "latent_heat_wm2" in forcing:
            latent = _number(forcing["latent_heat_wm2"], "latent_heat_wm2")
        else:
            rh = _number(forcing.get("relative_humidity_pct", 80.0),
                         "relative_humidity_pct", minimum=0.0, maximum=100.0)
            # Bulk aerodynamic latent-heat closure; explicitly low-confidence
            # without measured humidity, wind, and surface vapour pressure.
            latent = 0.0
            if surface.temperature_c >= -0.01:
                latent = (rh / 100.0 - 1.0) * 20.0 * _number(
                    forcing.get("wind_speed_ms", 0.0), "wind_speed_ms",
                    minimum=0.0, maximum=60.0
                )
        ground = _number(forcing.get("ground_heat_wm2", 0.0), "ground_heat_wm2")
        net_wm2 = net_sw + longwave + sensible + latent + ground
        return net_wm2 * 3600.0 * dt_h / 1_000_000.0, latent * 3600.0 * dt_h / 1_000_000.0

    def _add_snow(self, amount_mm: float, air_temp: float) -> None:
        if amount_mm <= 0:
            return
        layer = SnowLayer(
            ice_swe_mm=amount_mm,
            density_kg_m3=self.parameters.fresh_snow_density_kg_m3,
            temperature_c=min(0.0, air_temp),
            grain_radius_mm=0.12,
            albedo=0.88,
        )
        self.state.layers.append(layer)

    def _percolate(self) -> float:
        """Move liquid downward; refreeze against layer cold content; drain at base."""
        runoff = 0.0
        for index in range(len(self.state.layers) - 1, -1, -1):
            layer = self.state.layers[index]
            cold_capacity = layer.cold_content_mj_m2 / LATENT_HEAT_FUSION_MJ_KG
            refrozen = min(layer.liquid_swe_mm, cold_capacity)
            if refrozen > 0:
                layer.liquid_swe_mm -= refrozen
                layer.ice_swe_mm += refrozen
                # Freezing releases latent heat into the pre-existing ice.
                # Use the ice mass before adding the refrozen liquid.
                ice_before_refreezing = layer.ice_swe_mm - refrozen
                if ice_before_refreezing > 0:
                    layer.temperature_c = min(
                        0.0,
                        layer.temperature_c + refrozen * LATENT_HEAT_FUSION_MJ_KG /
                        (ice_before_refreezing * CP_ICE_MJ_KG_K)
                    )
                else:
                    # No pre-existing cold ice: liquid cannot refreeze from
                    # sensible cold content in this layer.
                    layer.ice_swe_mm -= refrozen
                    layer.liquid_swe_mm += refrozen
                    refrozen = 0.0
                layer.density_kg_m3 = min(
                    917.0, max(50.0, layer.density_kg_m3 + 0.25 * refrozen /
                               max(layer.depth_m * 1000.0, 0.05))
                )
                self.state.cumulative_refreezing_mm += refrozen
            capacity = self.parameters.liquid_retention_fraction * layer.ice_swe_mm
            excess = max(0.0, layer.liquid_swe_mm - capacity)
            if excess > 0:
                layer.liquid_swe_mm -= excess
                if index > 0:
                    self.state.layers[index - 1].liquid_swe_mm += excess
                else:
                    runoff += excess
        self.state.layers = [
            layer for layer in self.state.layers
            if layer.ice_swe_mm + layer.liquid_swe_mm > MASS_TOL_MM
        ]
        return runoff

    def _conduct_between_layers(self, dt_h: float) -> None:
        """Exchange sensible heat between adjacent layers without net energy gain.

        Uses an implicit two-layer transfer for each interface, avoiding
        temperature overshoot at long timesteps while conserving layer enthalpy.
        """
        conductivity = self.parameters.snow_thermal_conductivity_w_m_k
        for index in range(len(self.state.layers) - 1):
            lower = self.state.layers[index]
            upper = self.state.layers[index + 1]
            if lower.ice_swe_mm <= 0.0 or upper.ice_swe_mm <= 0.0:
                continue
            lower_capacity = lower.ice_swe_mm * CP_ICE_MJ_KG_K
            upper_capacity = upper.ice_swe_mm * CP_ICE_MJ_KG_K
            interface_distance_m = max(
                0.5 * (lower.depth_m + upper.depth_m), 0.01
            )
            conductance_mj_h_k = (
                conductivity * 3600.0 / 1_000_000.0 / interface_distance_m
            )
            temperature_difference = upper.temperature_c - lower.temperature_c
            denominator = 1.0 + conductance_mj_h_k * dt_h * (
                1.0 / lower_capacity + 1.0 / upper_capacity
            )
            transferred_mj_m2 = (
                conductance_mj_h_k * dt_h * temperature_difference / denominator
            )
            lower.temperature_c += transferred_mj_m2 / lower_capacity
            upper.temperature_c -= transferred_mj_m2 / upper_capacity

    def _compact_and_age(self, dt_h: float) -> None:
        for index, layer in enumerate(self.state.layers):
            layer.age_hours += dt_h
            # Empirical rate prior: temperature- and overburden-dependent
            # compaction; it changes depth, never water mass.
            overburden = sum(x.ice_swe_mm for x in self.state.layers[index + 1:])
            rate_h = self.parameters.compaction_rate_per_hour * (
                1.0 + overburden / self.parameters.compaction_overburden_scale_mm
            ) * math.exp(
                min(4.0, max(-4.0,
                    layer.temperature_c / self.parameters.compaction_temperature_scale_c))
            )
            compacted_density = layer.density_kg_m3 * (1.0 + rate_h * dt_h)
            # Compaction may densify ordinary snow toward 650 kg m-3, but it
            # must never reduce an already denser refrozen crust.
            layer.density_kg_m3 = min(
                917.0, max(layer.density_kg_m3, min(650.0, compacted_density))
            )
            layer.grain_radius_mm = min(
                2.5, layer.grain_radius_mm + dt_h *
                (self.parameters.grain_growth_base_mm_per_hour +
                 self.parameters.grain_growth_temperature_coefficient *
                 max(0.0, layer.temperature_c + 5.0))
            )
            layer.albedo = max(
                0.35, layer.albedo - dt_h *
                (self.parameters.albedo_decay_base_per_hour +
                 self.parameters.albedo_grain_coefficient * layer.grain_radius_mm)
            )

    def _merge_layers(self) -> None:
        while len(self.state.layers) > self.maximum_layers:
            a, b = self.state.layers[0], self.state.layers[1]
            ice = a.ice_swe_mm + b.ice_swe_mm
            liquid = a.liquid_swe_mm + b.liquid_swe_mm
            depth = a.depth_m + b.depth_m
            density = ice / depth if depth > 0 else max(a.density_kg_m3, b.density_kg_m3)
            merged = SnowLayer(
                ice_swe_mm=ice, liquid_swe_mm=liquid,
                density_kg_m3=min(917.0, max(50.0, density)),
                temperature_c=(a.temperature_c * max(a.ice_swe_mm, 1e-9) +
                               b.temperature_c * max(b.ice_swe_mm, 1e-9)) /
                              (max(a.ice_swe_mm, 1e-9) + max(b.ice_swe_mm, 1e-9)),
                grain_radius_mm=(a.grain_radius_mm + b.grain_radius_mm) / 2.0,
                albedo=(a.albedo + b.albedo) / 2.0,
                age_hours=(a.age_hours + b.age_hours) / 2.0,
            )
            self.state.layers[:2] = [merged]

    def step(self, forcing: Mapping[str, Any]) -> StepDiagnostics:
        if not isinstance(forcing, Mapping):
            raise ValueError("forcing must be a mapping")
        air_temp = _number(forcing.get("air_temperature_c"), "air_temperature_c",
                           minimum=-80.0, maximum=50.0)
        dt_h = _number(forcing.get("timestep_hours", 1.0), "timestep_hours",
                       minimum=1e-6, maximum=24.0)
        # Validate radiative forcing independently of snow presence: invalid
        # shortwave values must not bypass validation over bare ground.
        _number(forcing.get("shortwave_wm2", 0.0), "shortwave_wm2", minimum=0.0)
        # Positive latent heat flux represents vapour deposition. Until its
        # water-mass source is represented, reject it before mutating state.
        if "latent_heat_wm2" in forcing and _number(
            forcing["latent_heat_wm2"], "latent_heat_wm2"
        ) > 0.0:
            raise ValueError(
                "positive latent_heat_wm2 requires an implemented vapour-deposition mass source"
            )
        mass_before = self.state.total_swe_mm
        cold_before = self.state.cold_content_mj_m2
        snow, rain = self._phase_partition(forcing, air_temp)
        rain_temp = _number(
            forcing.get("rain_temperature_c", air_temp), "rain_temperature_c",
            minimum=-80.0, maximum=50.0,
        )
        # Sensible enthalpy carried by liquid precipitation, referenced to
        # liquid water at 0 C. It is an energy input only while a snowpack is
        # present; rain on bare ground leaves as immediate runoff.
        rain_advective_heat = rain * CP_WATER_MJ_KG_K * rain_temp
        self._add_snow(snow, air_temp)
        self.state.cumulative_precipitation_mm += snow + rain

        if not self.state.layers and rain > 0:
            # Rain on bare ground is not snowpack storage and is reported as
            # immediate runoff. Snowfall, if present, has already created a layer.
            runoff = rain
            self.state.cumulative_runoff_mm += runoff
            net_energy = 0.0
            latent_energy = 0.0
            rain_advective_heat = 0.0
            melt = sublimation = refreezing = 0.0
            energy_unresolved = 0.0
        else:
            if rain > 0 and self.state.layers:
                self.state.layers[-1].liquid_swe_mm += rain
            surface = self.state.layers[-1] if self.state.layers else None
            net_energy = latent_energy = melt = sublimation = 0.0
            if surface is not None:
                net_energy, latent_energy = self._energy_flux_mj_m2(
                    forcing, surface, air_temp, dt_h
                )
                # Sublimation is an external mass loss. Positive latent flux is
                # deposition and adds mass; negative flux removes mass.
                if latent_energy < 0:
                    sublimation = min(
                        self.state.ice_swe_mm,
                        -latent_energy / LATENT_HEAT_SUBLIMATION_MJ_KG
                    )
                    remaining = sublimation
                    for layer in reversed(self.state.layers):
                        take = min(layer.ice_swe_mm, remaining)
                        layer.ice_swe_mm -= take
                        remaining -= take
                        if remaining <= MASS_TOL_MM:
                            break
                    self.state.cumulative_sublimation_mm += sublimation
                # Positive latent heat flux is retained as an energy input.
                # Vapour deposition is not represented as a mass source in v0.1.

                # The latent flux is already accounted for by the
                # sublimation mass transfer above. Do not apply that same
                # energy loss a second time to the remaining snow temperature.
                energy_available = net_energy - latent_energy + rain_advective_heat
                if energy_available < 0:
                    surface.temperature_c = max(
                        -80.0,
                        surface.temperature_c + energy_available /
                        max(surface.ice_swe_mm * CP_ICE_MJ_KG_K, 1e-9)
                    )
                else:
                    warm = min(surface.cold_content_mj_m2, energy_available)
                    if surface.ice_swe_mm > 0 and warm > 0:
                        delta_t = warm / (surface.ice_swe_mm * CP_ICE_MJ_KG_K)
                        surface.temperature_c = min(0.0, surface.temperature_c + delta_t)
                    energy_available -= warm
                    if energy_available > 0 and surface.ice_swe_mm > 0:
                        melt = min(
                            surface.ice_swe_mm,
                            energy_available / LATENT_HEAT_FUSION_MJ_KG
                        )
                        surface.ice_swe_mm -= melt
                        surface.liquid_swe_mm += melt
                        surface.temperature_c = 0.0
                        self.state.cumulative_melt_mm += melt
                runoff = 0.0
                self._conduct_between_layers(dt_h)
                refreezing_before = self.state.cumulative_refreezing_mm
                runoff = self._percolate()
                refreezing = self.state.cumulative_refreezing_mm - refreezing_before
                self.state.cumulative_runoff_mm += runoff
                self._compact_and_age(dt_h)
                self._merge_layers()
                # Unused energy is explicitly reported, not silently assigned
                # to a fictitious physical state.
                energy_unresolved = max(
                    0.0, energy_available - max(
                        0.0, cold_before - self.state.cold_content_mj_m2
                    ) - melt * LATENT_HEAT_FUSION_MJ_KG
                )
            else:
                runoff = rain
                energy_unresolved = 0.0
                refreezing = 0.0

        mass_after = self.state.total_swe_mm
        expected = mass_before + snow + rain - sublimation - runoff
        residual = mass_after - expected
        if abs(residual) > MASS_TOL_MM:
            raise ArithmeticError(
                f"snowpack mass balance failed: residual={residual:.12g} mm"
            )
        self.state.validate()
        return StepDiagnostics(
            mass_before_mm=mass_before,
            snowfall_mm=snow,
            rainfall_mm=rain,
            sublimation_mm=sublimation,
            runoff_mm=runoff,
            mass_after_mm=mass_after,
            mass_balance_residual_mm=residual,
            net_energy_mj_m2=net_energy,
            cold_content_before_mj_m2=cold_before,
            cold_content_after_mj_m2=self.state.cold_content_mj_m2,
            melt_mm=melt,
            refreezing_mm=refreezing,
            energy_unresolved_mj_m2=energy_unresolved,
            rain_advective_heat_mj_m2=rain_advective_heat,
        )

    def run(self, forcings: Sequence[Mapping[str, Any]]) -> list[StepDiagnostics]:
        if not isinstance(forcings, Sequence) or isinstance(forcings, (str, bytes)):
            raise ValueError("forcings must be a sequence of mappings")
        return [self.step(forcing) for forcing in forcings]
