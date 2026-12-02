"""Diesel engine plant and sensor simulation package."""

from simulator.engine_model import (
    DieselEngineModel,
    EngineConfig,
    EngineSnapshot,
    EngineState,
    PlantDisturbances,
)
from simulator.profiles import OperatingProfile, ProfileSegment, load_scenarios
from simulator.sensor_simulator import (
    SENSOR_CHANNELS,
    ChannelNoiseConfig,
    SensorFaultMode,
    SensorFaultRule,
    SensorFrame,
    SensorReading,
    SensorSimulator,
)

__all__ = [
    "DieselEngineModel",
    "EngineConfig",
    "EngineState",
    "EngineSnapshot",
    "PlantDisturbances",
    "OperatingProfile",
    "ProfileSegment",
    "load_scenarios",
    "SENSOR_CHANNELS",
    "ChannelNoiseConfig",
    "SensorFaultMode",
    "SensorFaultRule",
    "SensorFrame",
    "SensorReading",
    "SensorSimulator",
]
